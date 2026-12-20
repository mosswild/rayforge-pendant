"""Tile grid data model, smart auto-layout, and JSON persistence."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import get_data_dir

logger = logging.getLogger(__name__)

GRID_COLUMNS = 4
MAX_SPAN = 4

VALID_KINDS = {"macro", "toggle_macro", "builtin"}
VALID_BUILTINS = {
    "toggle_pointer_alignment",
    "toggle_focus_laser",
    "frame",
    "frame_outline",
    "frame_overscan",
    "frame_outline_overscan",
    "pointer_dry_run",
    "home_all",
    "home_x",
    "home_y",
    "home_z",
    "move_to_origin",
    "zero_origin",
    "clear_alarm",
    "reconnect",
    "send_job",
    "send_command",
    "pause_resume",
    "cancel_job",
}

_ON_OFF_RE = re.compile(r"\b(on|off)\b", re.IGNORECASE)


@dataclass(frozen=True)
class MacroInfo:
    """Lightweight representation of a Rayforge machine macro."""

    uid: str
    name: str
    code: list[str]
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "name": self.name,
            "code": self.code,
            "enabled": self.enabled,
        }


def _normalize_pair_key(name: str) -> tuple[str, str] | None:
    """If name contains a standalone 'On' or 'Off' token, return (key, state)."""
    matches = list(_ON_OFF_RE.finditer(name))
    if not matches:
        return None
    match = matches[0]
    state = match.group(1).lower()
    # Remove the on/off token and collapse whitespace/dashes to form a match key.
    stripped = name[: match.start()] + name[match.end() :]
    key = re.sub(r"[\s\-_]+", " ", stripped).strip().lower()
    if not key:
        return None
    return key, state


def _short_label(name: str) -> str:
    """Create a concise tile label from a Rayforge macro name."""
    # Strip trailing parenthetical or ' - 40W Diode Laser' style suffixes.
    cleaned = re.split(r"\s+-\s+", name, maxsplit=1)[0].strip()
    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", cleaned).strip()
    return cleaned or name


def _guess_visuals(name: str) -> tuple[str, str]:
    """Pick a sensible default (icon, color) from a macro name."""
    lower = name.lower()
    if "crosshair" in lower and "zero" in lower:
        return "crosshair-zero", "#38bdf8"
    if "crosshair" in lower:
        return "crosshair", "#ef4444"
    if "zero" in lower or "origin" in lower:
        return "origin", "#38bdf8"
    if "fan" in lower or "exhaust" in lower or "air" in lower:
        return "fan", "#14b8a6"
    if "park" in lower:
        return "park", "#f59e0b"
    if "home" in lower:
        return "home", "#a855f7"
    if "lock" in lower:
        return "lock", "#64748b"
    return "bolt", "#38bdf8"


def _place_tile(
    occupied: set[tuple[int, int]],
    w: int,
    h: int,
    columns: int = GRID_COLUMNS,
) -> tuple[int, int]:
    """Find the first (col, row) where a w x h tile fits without overlap."""
    row = 0
    while True:
        for col in range(columns - w + 1):
            cells = [(col + dx, row + dy) for dx in range(w) for dy in range(h)]
            if all(cell not in occupied for cell in cells):
                occupied.update(cells)
                return col, row
        row += 1


def build_default_layout(macros: list[MacroInfo]) -> dict[str, Any]:
    """Generate a smart default 4-column layout from machine macros.

    Automatically pairs matching On/Off macros into composite toggle_macro tiles,
    places remaining macros, and appends core built-in actions (Pointer, Frame,
    Send Job) on the unified grid.
    """
    enabled_macros = [m for m in macros if m.enabled]

    # Group On/Off macro pairs by normalized key.
    pair_buckets: dict[str, dict[str, MacroInfo]] = {}
    for m in enabled_macros:
        parsed = _normalize_pair_key(m.name)
        if parsed is not None:
            key, state = parsed
            bucket = pair_buckets.setdefault(key, {})
            if state not in bucket:
                bucket[state] = m

    paired_uids: set[str] = set()
    valid_pairs: list[tuple[MacroInfo, MacroInfo]] = []
    for bucket in pair_buckets.values():
        if "on" in bucket and "off" in bucket:
            on_m, off_m = bucket["on"], bucket["off"]
            valid_pairs.append((on_m, off_m))
            paired_uids.add(on_m.uid)
            paired_uids.add(off_m.uid)

    singles = [m for m in enabled_macros if m.uid not in paired_uids]

    occupied: set[tuple[int, int]] = set()
    tiles: list[dict[str, Any]] = []

    # 1. Place single macros first (give primary origin/park macros 2x1 width).
    for idx, m in enumerate(singles):
        icon, color = _guess_visuals(m.name)
        lower = m.name.lower()
        w = 2 if ("zero" in lower or "park" in lower or "return" in lower) else 1
        col, row = _place_tile(occupied, w, 1)
        tiles.append(
            {
                "id": f"tile_macro_{idx}_{m.uid[:8]}",
                "kind": "macro",
                "macro_uid": m.uid,
                "label": _short_label(m.name),
                "col": col,
                "row": row,
                "w": w,
                "h": 1,
                "icon": icon,
                "color": color,
                "show_label": True,
            }
        )

    # 2. Place composite ON/OFF toggle macros.
    for idx, (on_m, off_m) in enumerate(valid_pairs):
        icon, color = _guess_visuals(on_m.name)
        base_label = _ON_OFF_RE.sub("", _short_label(on_m.name)).strip(" -_")
        base_label = base_label or _short_label(on_m.name)
        off_icon = f"{icon}-off" if icon == "crosshair" else icon
        col, row = _place_tile(occupied, 1, 1)
        tiles.append(
            {
                "id": f"tile_toggle_{idx}_{on_m.uid[:8]}",
                "kind": "toggle_macro",
                "on_macro_uid": on_m.uid,
                "off_macro_uid": off_m.uid,
                "col": col,
                "row": row,
                "w": 1,
                "h": 1,
                "show_label": True,
                "on_state": {
                    "icon": icon,
                    "color": color,
                    "label": f"{base_label} On",
                },
                "off_state": {
                    "icon": off_icon,
                    "color": "#475569",
                    "label": f"{base_label} Off",
                },
            }
        )

    # 3. Append core built-in Rayforge actions on a fresh row.
    next_row = max((r for _, r in occupied), default=-1) + 1
    for col_idx, spec in enumerate(
        [
            {
                "id": "tile_builtin_pointer",
                "kind": "builtin",
                "action": "toggle_pointer_alignment",
                "col": 0,
                "row": next_row,
                "w": 1,
                "h": 1,
                "show_label": True,
                "on_state": {
                    "icon": "pointer",
                    "color": "#38bdf8",
                    "label": "Pointer",
                },
                "off_state": {
                    "icon": "pointer",
                    "color": "#475569",
                    "label": "Pointer",
                },
            },
            {
                "id": "tile_builtin_frame",
                "kind": "builtin",
                "action": "frame",
                "label": "Frame",
                "col": 1,
                "row": next_row,
                "w": 1,
                "h": 1,
                "icon": "frame",
                "color": "#a855f7",
                "show_label": True,
            },
            {
                "id": "tile_builtin_send",
                "kind": "builtin",
                "action": "send_job",
                "label": "Send Job",
                "col": 2,
                "row": next_row,
                "w": 2,
                "h": 1,
                "icon": "send",
                "color": "#22c55e",
                "show_label": True,
            },
        ]
    ):
        _ = col_idx
        tiles.append(spec)

    return {
        "columns": GRID_COLUMNS,
        "jog_collapsed": False,
        "tiles": tiles,
    }


def _sanitize_state(raw: Any, default_icon: str, default_color: str, default_label: str) -> dict[str, str]:
    if not isinstance(raw, dict):
        raw = {}
    return {
        "icon": str(raw.get("icon") or default_icon),
        "color": str(raw.get("color") or default_color),
        "label": str(raw.get("label") if raw.get("label") is not None else default_label),
    }


def sanitize_layout(data: Any) -> dict[str, Any]:
    """Validate and clamp a layout payload to safe grid bounds."""
    if not isinstance(data, dict):
        raise ValueError("Layout must be a JSON object")

    columns = GRID_COLUMNS
    jog_collapsed = bool(data.get("jog_collapsed", False))
    raw_tiles = data.get("tiles", [])
    if not isinstance(raw_tiles, list):
        raise ValueError("Layout 'tiles' must be a list")

    tiles: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, item in enumerate(raw_tiles):
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind", ""))
        if kind not in VALID_KINDS:
            continue

        tile_id = str(item.get("id") or f"tile_{idx}").strip()
        while tile_id in seen_ids:
            tile_id = f"{tile_id}_{idx}"
        seen_ids.add(tile_id)

        w = max(1, min(MAX_SPAN, int(item.get("w", 1))))
        h = max(1, min(MAX_SPAN, int(item.get("h", 1))))
        col = max(0, min(columns - w, int(item.get("col", 0))))
        row = max(0, int(item.get("row", 0)))
        show_label = bool(item.get("show_label", True))

        base: dict[str, Any] = {
            "id": tile_id,
            "kind": kind,
            "col": col,
            "row": row,
            "w": w,
            "h": h,
            "show_label": show_label,
        }

        if kind == "macro":
            base["macro_uid"] = str(item.get("macro_uid", ""))
            base["label"] = str(item.get("label", ""))
            base["icon"] = str(item.get("icon", "bolt"))
            base["color"] = str(item.get("color", "#38bdf8"))
        elif kind == "toggle_macro":
            base["on_macro_uid"] = str(item.get("on_macro_uid", ""))
            base["off_macro_uid"] = str(item.get("off_macro_uid", ""))
            base["on_state"] = _sanitize_state(item.get("on_state"), "bolt", "#38bdf8", "On")
            base["off_state"] = _sanitize_state(item.get("off_state"), "bolt", "#475569", "Off")
        elif kind == "builtin":
            action = str(item.get("action", ""))
            if action not in VALID_BUILTINS:
                continue
            base["action"] = action
            if action in ("toggle_pointer_alignment", "toggle_focus_laser") or "on_state" in item:
                default_icon = "crosshair" if action == "toggle_focus_laser" else "pointer"
                default_label = "Focus Laser" if action == "toggle_focus_laser" else "Pointer"
                default_on_color = "#f59e0b" if action == "toggle_focus_laser" else "#38bdf8"
                base["on_state"] = _sanitize_state(item.get("on_state"), default_icon, default_on_color, default_label)
                base["off_state"] = _sanitize_state(item.get("off_state"), default_icon, "#475569", default_label)
            else:
                base["label"] = str(item.get("label", action.replace("_", " ").title()))
                base["icon"] = str(item.get("icon", "bolt"))
                base["color"] = str(item.get("color", "#38bdf8"))

        tiles.append(base)

    return {
        "columns": columns,
        "jog_collapsed": jog_collapsed,
        "tiles": tiles,
    }


def _heal_macro_uids(layout: dict[str, Any], macros: list[MacroInfo]) -> bool:
    """Relink stale macro UIDs (e.g. from mock/imported layouts) by matching label/name."""
    if not macros:
        return False
    valid_uids = {m.uid for m in macros}
    changed = False

    def _find_match(label: str) -> str | None:
        needle = label.strip().lower()
        if not needle:
            return None
        for m in macros:
            if m.name.lower() == needle or _short_label(m.name).lower() == needle:
                return m.uid
        for m in macros:
            if needle in m.name.lower():
                return m.uid
        return None

    for tile in layout.get("tiles", []):
        if tile.get("kind") == "macro":
            uid = tile.get("macro_uid", "")
            if uid not in valid_uids:
                matched = _find_match(str(tile.get("label", "")))
                if matched:
                    tile["macro_uid"] = matched
                    changed = True
        elif tile.get("kind") == "toggle_macro":
            on_uid = tile.get("on_macro_uid", "")
            off_uid = tile.get("off_macro_uid", "")
            if on_uid not in valid_uids:
                matched = _find_match(str(tile.get("on_state", {}).get("label", "")))
                if matched:
                    tile["on_macro_uid"] = matched
                    changed = True
            if off_uid not in valid_uids:
                matched = _find_match(str(tile.get("off_state", {}).get("label", "")))
                if matched:
                    tile["off_macro_uid"] = matched
                    changed = True
    return changed


class LayoutStore:
    """Persists per-machine tile layouts as JSON files."""

    def __init__(self, data_dir: Path | None = None):
        self.data_dir = get_data_dir(data_dir)

    def _path_for(self, machine_uid: str) -> Path:
        safe_uid = re.sub(r"[^a-zA-Z0-9_\-]", "_", machine_uid or "default")
        return self.data_dir / f"layout_{safe_uid}.json"

    def load(self, machine_uid: str, macros: list[MacroInfo]) -> dict[str, Any]:
        path = self._path_for(machine_uid)
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                clean = sanitize_layout(raw)
                if _heal_macro_uids(clean, macros):
                    self.save(machine_uid, clean)
                return clean
            except Exception as exc:  # noqa: BLE001
                logger.warning("Invalid layout at %s (%s); rebuilding default", path, exc)
        layout = build_default_layout(macros)
        self.save(machine_uid, layout)
        return layout

    def save(self, machine_uid: str, layout: dict[str, Any]) -> dict[str, Any]:
        clean = sanitize_layout(layout)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        path = self._path_for(machine_uid)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(clean, indent=2), encoding="utf-8")
        tmp.replace(path)
        return clean
