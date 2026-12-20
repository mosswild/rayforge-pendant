"""Minimal pure-Python ISO/IEC 18004 QR Code encoder (Byte mode, EC Level L).

Supports Versions 1 through 6 (up to 134 UTF-8 bytes), which easily covers
local LAN URLs with optional auth tokens, with zero third-party dependencies.
"""

from __future__ import annotations

# (version, total_codewords, ec_codewords_per_block, num_blocks, data_capacity_bytes, alignment_centers)
_VERSION_SPECS: list[tuple[int, int, int, int, int, list[int]]] = [
    (1, 26, 7, 1, 17, []),
    (2, 44, 10, 1, 32, [6, 18]),
    (3, 70, 15, 1, 53, [6, 22]),
    (4, 100, 20, 1, 78, [6, 26]),
    (5, 134, 26, 1, 106, [6, 30]),
    (6, 172, 18, 2, 134, [6, 34]),
]

# Precomputed GF(256) log/antilog tables with primitive polynomial 0x11d.
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        factor = [1, _EXP[i]]
        nxt = [0] * (len(poly) + 1)
        for p_idx, p_val in enumerate(poly):
            for f_idx, f_val in enumerate(factor):
                nxt[p_idx + f_idx] ^= _gf_mul(p_val, f_val)
        poly = nxt
    return poly


def _rs_remainder(data: list[int], ec_count: int) -> list[int]:
    gen = _rs_generator(ec_count)
    rem = list(data) + [0] * ec_count
    for i in range(len(data)):
        coef = rem[i]
        if coef != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data) :]


def _select_version(byte_len: int) -> tuple[int, int, int, int, int, list[int]]:
    for spec in _VERSION_SPECS:
        if byte_len <= spec[4]:
            return spec
    raise ValueError(f"QR payload too long ({byte_len} bytes; max 134)")


def _encode_data_codewords(payload: bytes, data_codewords: int) -> list[int]:
    bits: list[int] = []

    def append_bits(val: int, length: int) -> None:
        for shift in range(length - 1, -1, -1):
            bits.append((val >> shift) & 1)

    # Mode indicator: Byte mode = 0100
    append_bits(0b0100, 4)
    # Character count indicator (8 bits for versions 1-9)
    append_bits(len(payload), 8)
    for b in payload:
        append_bits(b, 8)

    max_bits = data_codewords * 8
    # Terminator (up to 4 zero bits)
    terminator = min(4, max_bits - len(bits))
    append_bits(0, terminator)
    # Pad to byte boundary
    while len(bits) % 8 != 0:
        bits.append(0)

    out: list[int] = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i : i + 8]:
            byte_val = (byte_val << 1) | b
        out.append(byte_val)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(out) < data_codewords:
        out.append(pad_bytes[pad_idx % 2])
        pad_idx += 1
    return out


def _interleave_blocks(data: list[int], ec_per_block: int, num_blocks: int) -> list[int]:
    block_size = len(data) // num_blocks
    data_blocks = [
        data[i * block_size : (i + 1) * block_size] for i in range(num_blocks)
    ]
    ec_blocks = [_rs_remainder(blk, ec_per_block) for blk in data_blocks]

    result: list[int] = []
    for i in range(block_size):
        for blk in data_blocks:
            result.append(blk[i])
    for i in range(ec_per_block):
        for blk in ec_blocks:
            result.append(blk[i])
    return result


def _format_bits(mask: int) -> int:
    # EC level L = 01 (bits 4..3), mask = 3 bits (2..0)
    data = (0b01 << 3) | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ (0x537 if (rem >> 9) & 1 else 0)
    return ((data << 10) | rem) ^ 0x5412


def _build_base_matrix(version: int, align_centers: list[int]) -> tuple[list[list[bool]], list[list[bool]]]:
    size = 17 + 4 * version
    modules = [[False] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, dark: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            modules[r][c] = dark
            is_func[r][c] = True

    # Finder patterns + separators
    def draw_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                else:
                    dark = False
                set_func(r, c, dark)

    draw_finder(0, 0)
    draw_finder(0, size - 7)
    draw_finder(size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        dark = (i % 2) == 0
        set_func(6, i, dark)
        set_func(i, 6, dark)

    # Alignment patterns
    for r_center in align_centers:
        for c_center in align_centers:
            if is_func[r_center][c_center]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    set_func(r_center + dr, c_center + dc, dark)

    # Dark module
    set_func(size - 8, 8, True)

    # Reserve format info strips
    for i in range(9):
        if not is_func[8][i]:
            set_func(8, i, False)
        if not is_func[i][8]:
            set_func(i, 8, False)
    for i in range(8):
        set_func(8, size - 1 - i, False)
        set_func(size - 1 - i, 8, False)

    return modules, is_func


def _write_format_info(modules: list[list[bool]], mask: int) -> None:
    size = len(modules)
    bits = _format_bits(mask)

    # Around top-left finder
    for i in range(6):
        modules[i][8] = bool((bits >> i) & 1)
    modules[7][8] = bool((bits >> 6) & 1)
    modules[8][8] = bool((bits >> 7) & 1)
    modules[8][7] = bool((bits >> 8) & 1)
    for i in range(9, 15):
        modules[8][14 - i] = bool((bits >> i) & 1)

    # Around top-right & bottom-left finders
    for i in range(8):
        modules[8][size - 1 - i] = bool((bits >> i) & 1)
    for i in range(8, 15):
        modules[size - 15 + i][8] = bool((bits >> i) & 1)


def _place_codewords(
    modules: list[list[bool]],
    is_func: list[list[bool]],
    codewords: list[int],
) -> None:
    size = len(modules)
    bit_stream: list[bool] = []
    for cw in codewords:
        for shift in range(7, -1, -1):
            bit_stream.append(bool((cw >> shift) & 1))

    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for dc in (0, -1):
                c = col + dc
                if not is_func[row][c]:
                    modules[row][c] = bit_stream[bit_idx] if bit_idx < len(bit_stream) else False
                    bit_idx += 1
        upward = not upward
        col -= 2


def _mask_predicate(mask: int, r: int, c: int) -> bool:
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _penalty_score(modules: list[list[bool]]) -> int:
    size = len(modules)
    score = 0
    # Rule 1: adjacent modules in row/col of same color
    for r in range(size):
        run_len = 1
        for c in range(1, size):
            if modules[r][c] == modules[r][c - 1]:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)
    for c in range(size):
        run_len = 1
        for r in range(1, size):
            if modules[r][c] == modules[r - 1][c]:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)
    # Rule 2: 2x2 blocks
    for r in range(size - 1):
        for c in range(size - 1):
            v = modules[r][c]
            if v == modules[r][c + 1] == modules[r + 1][c] == modules[r + 1][c + 1]:
                score += 3
    # Rule 4: balance of dark modules
    dark = sum(1 for row in modules for cell in row if cell)
    total = size * size
    k = abs(dark * 20 - total * 10) // total
    score += k * 10
    return score


def encode_qr_matrix(text: str) -> list[list[bool]]:
    """Encode text into a square boolean QR module matrix (True = dark)."""
    payload = text.encode("utf-8")
    version, total_cw, ec_per_block, num_blocks, _cap, align = _select_version(len(payload))
    data_cw_count = total_cw - ec_per_block * num_blocks
    data_cw = _encode_data_codewords(payload, data_cw_count)
    codewords = _interleave_blocks(data_cw, ec_per_block, num_blocks)

    base, is_func = _build_base_matrix(version, align)
    _place_codewords(base, is_func, codewords)

    size = len(base)
    best_matrix: list[list[bool]] | None = None
    best_score = 10**9

    for mask in range(8):
        cand = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not is_func[r][c] and _mask_predicate(mask, r, c):
                    cand[r][c] = not cand[r][c]
        _write_format_info(cand, mask)
        sc = _penalty_score(cand)
        if sc < best_score:
            best_score = sc
            best_matrix = cand

    assert best_matrix is not None
    return best_matrix


def encode_qr_svg(text: str, quiet_zone: int = 4, scale: int = 8) -> str:
    """Encode text into a standalone SVG string."""
    matrix = encode_qr_matrix(text)
    size = len(matrix)
    dim = (size + 2 * quiet_zone) * scale
    rects: list[str] = []
    for r, row in enumerate(matrix):
        for c, dark in enumerate(row):
            if dark:
                x = (c + quiet_zone) * scale
                y = (r + quiet_zone) * scale
                rects.append(f'<rect x="{x}" y="{y}" width="{scale}" height="{scale}"/>')
    body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" '
        f'width="{dim}" height="{dim}" shape-rendering="crispEdges">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<g fill="#000000">{body}</g></svg>'
    )
