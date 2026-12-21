"""Standalone mock MachineBridge and dev server for iterating without Rayforge.

Run with:
    python3 -m rayforge_pendant.mock_server --port 8765
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .config import PendantSettings, build_pendant_urls
from .layout import LayoutStore, MacroInfo
from .server import PendantHttpServer

logger = logging.getLogger(__name__)

ARTISAN_MOCK_MACROS: list[MacroInfo] = [
    MacroInfo("9daf3e82-a630-408a-bf22-d0b3f7fd5392", "Crosshair On - 40W Diode Laser", ["M2000 L13 P1"]),
    MacroInfo("beefe0e0-9fbc-48a7-b4cf-cbf038ac2c61", "Crosshair Off - 40W Diode Laser", ["M2000 L13 P0"]),
    MacroInfo("ae986c41-25d0-483f-9fe5-e3804764613b", "Zero Origin at Crosshair", ["G92 X21.6 Y0 Z0"]),
    MacroInfo("11111111-2222-3333-4444-555555555555", "Zero Origin Here", ["G92 X0 Y0 Z0"]),
    MacroInfo("3b77acef-1814-432e-9894-16ee2193bc56", "Enclosure Fan On", ["M2000 W2 P100"]),
    MacroInfo("4d957d1d-97af-48a5-a58f-e3e2d1cb2021", "Enclosure Fan Off", ["M2000 W2 P0"]),
    MacroInfo("66666666-7777-8888-9999-aaaaaaaaaaaa", "Park Head (Upper Right)", ["G90", "G53 G0 X380 Y380 F3000"]),
    MacroInfo("bbbbbbbb-cccc-dddd-eeee-ffffffffffff", "Return to Origin (Crosshair)", ["G90", "G0 X21.6 Y0 F3000"]),
]


class MockMachineBridge:
    """In-memory mock Rayforge machine for local UI development and tests."""

    def __init__(
        self,
        machine_uid: str = "mock-demo-laser",
        machine_name: str = "Demo Laser (Mock)",
        macros: list[MacroInfo] | None = None,
    ):
        self.machine_uid = machine_uid
        self.machine_name = machine_name
        self._macros = list(macros) if macros is not None else list(ARTISAN_MOCK_MACROS)
        self._lock = threading.Lock()
        self._listeners: list[Callable[[dict[str, Any]], None]] = []
        self._toggle_states: dict[str, bool] = {}
        self._connected = True
        self._status = "IDLE"
        self._pointer_alignment = False
        self._focus_laser = False
        self._pos = {"x": 21.6, "y": 0.0, "z": 12.0}
        self._job_timer: threading.Timer | None = None
        self._job_started_at: float | None = None
        self._job_duration_s: float = 8.0
        self.action_log: list[tuple[str, Any]] = []

    def add_state_listener(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_state_listener(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def _notify(self) -> None:
        snap = self.get_snapshot()
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(snap)
            except Exception:  # noqa: BLE001
                pass

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            job_progress: dict[str, Any] | None = None
            if self._status in ("RUN", "HOLD") and self._job_started_at is not None:
                elapsed = max(0.0, time.monotonic() - self._job_started_at)
                pct = min(100.0, (elapsed / self._job_duration_s) * 100.0)
                eta = max(0.0, self._job_duration_s - elapsed)
                job_progress = {
                    "percent": round(pct, 1),
                    "elapsed_seconds": round(elapsed, 1),
                    "eta_seconds": round(eta, 1),
                }
            return {
                "machine_uid": self.machine_uid,
                "machine_name": self.machine_name,
                "connected": self._connected,
                "status": self._status if self._connected else "DISCONNECTED",
                "can_run_macros": self._connected and self._status == "IDLE",
                "pointer_alignment_enabled": self._pointer_alignment,
                "focus_laser_enabled": self._focus_laser,
                "position": dict(self._pos),
                "job_progress": job_progress,
                "macros": [m.to_dict() for m in self._macros],
                "toggle_states": dict(self._toggle_states),
            }

    def get_macros(self) -> list[MacroInfo]:
        return list(self._macros)

    def get_toggle_states(self) -> dict[str, bool]:
        with self._lock:
            return dict(self._toggle_states)

    def set_toggle_state(self, tile_id: str, is_on: bool) -> None:
        with self._lock:
            self._toggle_states[tile_id] = bool(is_on)
        self._notify()

    def execute_macro(self, macro_uid: str) -> None:
        with self._lock:
            self.action_log.append(("macro", macro_uid))
            if macro_uid == "ae986c41-25d0-483f-9fe5-e3804764613b":
                self._pos = {"x": 21.6, "y": 0.0, "z": 0.0}
            elif macro_uid == "11111111-2222-3333-4444-555555555555":
                self._pos = {"x": 0.0, "y": 0.0, "z": 0.0}
            elif macro_uid == "66666666-7777-8888-9999-aaaaaaaaaaaa":
                self._pos["x"] = 380.0
                self._pos["y"] = 380.0
        logger.info("[mock] execute_macro %s", macro_uid)
        self._notify()

    def jog(self, axis: str, distance: float) -> None:
        key = axis.lower()
        if key not in ("x", "y", "z"):
            raise ValueError(f"Invalid jog axis: {axis}")
        with self._lock:
            self._pos[key] = round(self._pos[key] + float(distance), 3)
            self.action_log.append(("jog", (axis.upper(), float(distance))))
        logger.info("[mock] jog %s %+g mm -> %s", axis.upper(), distance, self._pos)
        self._notify()

    def toggle_pointer_alignment(self) -> bool:
        with self._lock:
            self._pointer_alignment = not self._pointer_alignment
            val = self._pointer_alignment
            self.action_log.append(("pointer_alignment", val))
        logger.info("[mock] pointer_alignment -> %s", val)
        self._notify()
        return val

    def toggle_focus_laser(self) -> bool:
        with self._lock:
            self._focus_laser = not self._focus_laser
            val = self._focus_laser
            self.action_log.append(("focus_laser", val))
        logger.info("[mock] focus_laser -> %s", val)
        self._notify()
        return val

    def pointer_dry_run(self) -> None:
        with self._lock:
            self.action_log.append(("pointer_dry_run", None))
        logger.info("[mock] pointer_dry_run")
        self._notify()

    def move_to_origin(self) -> None:
        with self._lock:
            self._pos["x"] = 0.0
            self._pos["y"] = 0.0
            self.action_log.append(("move_to_origin", None))
        logger.info("[mock] move_to_origin")
        self._notify()

    def zero_origin(self) -> None:
        with self._lock:
            self._pos = {"x": 0.0, "y": 0.0, "z": 0.0}
            self.action_log.append(("zero_origin", None))
        logger.info("[mock] zero_origin")
        self._notify()

    def clear_alarm(self) -> None:
        with self._lock:
            if self._status == "ALARM":
                self._status = "IDLE"
            self.action_log.append(("clear_alarm", None))
        logger.info("[mock] clear_alarm")
        self._notify()

    def reconnect(self) -> None:
        with self._lock:
            self._connected = True
            self._status = "IDLE"
            self.action_log.append(("reconnect", None))
        logger.info("[mock] reconnect")
        self._notify()

    def frame(self, outline: bool = False, overscan: bool = False) -> None:
        with self._lock:
            self.action_log.append(("frame", {"outline": outline, "overscan": overscan}))
        logger.info("[mock] frame outline=%s overscan=%s", outline, overscan)
        self._notify()

    def home(self, axis: str = "all") -> None:
        with self._lock:
            if axis == "all":
                self._pos = {"x": 0.0, "y": 0.0, "z": 0.0}
            elif axis.lower() in self._pos:
                self._pos[axis.lower()] = 0.0
            self.action_log.append(("home", axis))
        logger.info("[mock] home %s", axis)
        self._notify()

    def send_job(self) -> None:
        with self._lock:
            self._status = "RUN"
            self._job_started_at = time.monotonic()
            for tid in list(self._toggle_states):
                if "crosshair" in tid.lower():
                    self._toggle_states[tid] = False
            self.action_log.append(("send_job", None))
            if self._job_timer is not None:
                self._job_timer.cancel()
            self._job_timer = threading.Timer(self._job_duration_s, self._finish_mock_job)
            self._job_timer.daemon = True
            self._job_timer.start()
        logger.info("[mock] send_job started (auto-finishes in 8s)")
        self._notify()

    def _finish_mock_job(self) -> None:
        with self._lock:
            if self._status == "RUN":
                self._status = "IDLE"
                self._job_started_at = None
        self._notify()

    def pause_resume(self) -> None:
        with self._lock:
            if self._status == "RUN":
                self._status = "HOLD"
            elif self._status == "HOLD":
                self._status = "RUN"
            self.action_log.append(("pause_resume", self._status))
        self._notify()

    def cancel_job(self) -> None:
        with self._lock:
            if self._job_timer is not None:
                self._job_timer.cancel()
                self._job_timer = None
            self._status = "IDLE"
            self.action_log.append(("cancel_job", None))
        logger.info("[mock] STOP / cancel_job")
        self._notify()

    def send_gcode(self, gcode: str) -> None:
        cleaned = "\n".join(line.strip() for line in gcode.splitlines() if line.strip())
        if not cleaned:
            raise ValueError("G-code command cannot be empty")
        with self._lock:
            self.action_log.append(("gcode", cleaned))
        logger.info("[mock] send_gcode:\n%s", cleaned)
        self._notify()

    def get_job_preview(self) -> tuple[bytes, str]:
        """Render a mock SVG machine-bed preview for standalone dev and tests."""
        import math

        with self._lock:
            px = max(0.0, min(400.0, self._pos["x"]))
            py = max(0.0, min(400.0, self._pos["y"]))
        # Map 400x400 mm bed (origin bottom-left) onto 440x260 viewBox
        bx, by, bw, bh = 100, 18, 240, 224
        hx = bx + (px / 400.0) * bw
        hy = by + bh - (py / 400.0) * bh
        grid_lines = []
        for i in range(1, 8):
            gx = bx + (bw / 8.0) * i
            gy = by + (bh / 8.0) * i
            grid_lines.append(f'<line x1="{gx:.1f}" y1="{by}" x2="{gx:.1f}" y2="{by+bh}" stroke="#1f2937" stroke-width="1"/>')
            grid_lines.append(f'<line x1="{bx}" y1="{gy:.1f}" x2="{bx+bw}" y2="{gy:.1f}" stroke="#1f2937" stroke-width="1"/>')

        # Build a crisp 12-tooth laser-cut gear outline centered at (220, 130)
        cx, cy = 220.0, 130.0
        teeth = 12
        r_outer, r_inner = 48.0, 39.0
        pts: list[str] = []
        for i in range(teeth * 4):
            ang = (i / (teeth * 4)) * 2.0 * math.pi
            r = r_outer if (i % 4) in (1, 2) else r_inner
            pts.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
        gear_poly = " ".join(pts)

        # 6 radial lightening holes inside the gear
        holes = []
        for k in range(6):
            ang = (k / 6.0) * 2.0 * math.pi
            x = cx + 25.0 * math.cos(ang)
            y = cy + 25.0 * math.sin(ang)
            holes.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6.5" fill="#111720" stroke="#f59e0b" stroke-width="1.6"/>'
            )

        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 260">'
            '<rect width="440" height="260" fill="#090d12"/>'
            f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#111720" stroke="#334155" stroke-width="1.5" rx="4"/>'
            + "".join(grid_lines)
            + '<rect x="166" y="76" width="108" height="108" fill="rgba(56,189,248,0.08)" stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="5 3" rx="3"/>'
            + f'<polygon points="{gear_poly}" fill="rgba(245,158,11,0.18)" stroke="#f59e0b" stroke-width="2" stroke-linejoin="round"/>'
            + "".join(holes)
            + f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="11" fill="#111720" stroke="#f59e0b" stroke-width="1.8"/>'
            + f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="5" fill="#ef4444" stroke="#ffffff" stroke-width="1.5"/>'
            + f'<text x="{bx+6}" y="{by+bh-6}" fill="#64748b" font-family="ui-monospace,monospace" font-size="10">0,0</text>'
            + f'<text x="{bx+bw-48}" y="{by+13}" fill="#64748b" font-family="ui-monospace,monospace" font-size="10">400×400</text>'
            + "</svg>"
        )
        return svg.encode("utf-8"), "image/svg+xml"

    def get_octoprint_endpoint(self) -> tuple[str, str] | None:
        return None

    def detach(self) -> None:
        if self._job_timer is not None:
            self._job_timer.cancel()
            self._job_timer = None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Rayforge Web Pendant in standalone mock mode")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--pin", default="")
    parser.add_argument("--webcam-url", default="")
    parser.add_argument("--data-dir", default="")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    settings = PendantSettings(
        enabled=True,
        host=args.host,
        port=args.port,
        pin=args.pin,
        webcam_url=args.webcam_url,
    )
    data_dir = Path(args.data_dir).expanduser() if args.data_dir else None
    bridge = MockMachineBridge()
    server = PendantHttpServer(
        bridge=bridge,
        settings=settings,
        layout_store=LayoutStore(data_dir=data_dir),
    )
    server.start()
    primary, ip_url = build_pendant_urls(server.port, settings.pin)
    print(f"\n  Rayforge Web Pendant (MOCK MODE)\n  Local:   http://localhost:{server.port}/\n  Network: {primary}\n  IP:      {ip_url}\n")

    stop_event = threading.Event()

    def _handle_sig(signum: int, frame: Any) -> None:
        _ = (signum, frame)
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    try:
        while not stop_event.is_set():
            time.sleep(0.25)
    finally:
        server.stop()
        bridge.detach()
    return 0


if __name__ == "__main__":
    sys.exit(main())
