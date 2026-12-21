"""Machine bridge abstraction and thread-safe Rayforge GTK4 implementation."""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Protocol

from .layout import MacroInfo

logger = logging.getLogger(__name__)

MAIN_THREAD_TIMEOUT = 15.0


class MachineBridge(Protocol):
    """Interface used by the HTTP/WS server to query and control Rayforge."""

    def add_state_listener(self, callback: Callable[[dict[str, Any]], None]) -> None: ...
    def remove_state_listener(self, callback: Callable[[dict[str, Any]], None]) -> None: ...
    def get_snapshot(self) -> dict[str, Any]: ...
    def get_macros(self) -> list[MacroInfo]: ...
    def get_toggle_states(self) -> dict[str, bool]: ...
    def set_toggle_state(self, tile_id: str, is_on: bool) -> None: ...
    def execute_macro(self, macro_uid: str) -> None: ...
    def jog(self, axis: str, distance: float) -> None: ...
    def toggle_pointer_alignment(self) -> bool: ...
    def toggle_focus_laser(self) -> bool: ...
    def frame(self, outline: bool = False, overscan: bool = False) -> None: ...
    def pointer_dry_run(self) -> None: ...
    def home(self, axis: str = "all") -> None: ...
    def move_to_origin(self) -> None: ...
    def zero_origin(self) -> None: ...
    def clear_alarm(self) -> None: ...
    def reconnect(self) -> None: ...
    def send_job(self) -> None: ...
    def send_gcode(self, gcode: str) -> None: ...
    def pause_resume(self) -> None: ...
    def cancel_job(self) -> None: ...
    def get_job_preview(self) -> tuple[bytes, str]: ...
    def get_octoprint_endpoint(self) -> tuple[str, str] | None: ...
    def detach(self) -> None: ...


class RayforgeMachineBridge:
    """Thread-safe bridge to a live Rayforge MainWindow / Machine instance.

    Every GTK4 / machine_cmd call is marshaled onto the GTK main thread via
    GLib.idle_add so background aiohttp threads never touch GTK directly.
    """

    def __init__(self, main_window: Any):
        self._window = main_window
        self._lock = threading.Lock()
        self._listeners: list[Callable[[dict[str, Any]], None]] = []
        self._toggle_states: dict[str, bool] = {}
        self._focus_laser_on: bool = False
        self._attached_machine: Any | None = None
        self._attached_config: Any | None = None
        self._connected_signals: list[tuple[Any, Any]] = []
        self._config_signals: list[tuple[Any, Any]] = []
        self._attach_config_signal()
        self._attach_signals()

    def _run_on_main(self, func: Callable[..., Any], *args: Any) -> Any:
        from gi.repository import GLib

        done = threading.Event()
        box: dict[str, Any] = {}

        def _invoke() -> bool:
            try:
                box["result"] = func(*args)
            except BaseException as exc:  # noqa: BLE001
                box["error"] = exc
            finally:
                done.set()
            return GLib.SOURCE_REMOVE

        GLib.idle_add(_invoke)
        if not done.wait(timeout=MAIN_THREAD_TIMEOUT):
            raise TimeoutError("Rayforge main thread did not respond in time")
        if "error" in box:
            raise box["error"]
        return box.get("result")

    def _get_config_main(self) -> Any | None:
        doc_editor = getattr(self._window, "doc_editor", None)
        context = getattr(doc_editor, "context", None) if doc_editor else None
        config = getattr(context, "config", None) if context else None
        if config is not None:
            return config
        win_ctx = getattr(self._window, "context", None)
        return getattr(win_ctx, "config", None) if win_ctx else None

    def _get_machine_main(self) -> Any | None:
        config = self._get_config_main()
        if config is not None and getattr(config, "machine", None) is not None:
            return config.machine
        return None

    def _attach_config_signal(self) -> None:
        """Listen for active-machine switches in Rayforge config."""
        try:
            config = self._get_config_main()
            if config is None or config is self._attached_config:
                return
            self._attached_config = config
            sig = getattr(config, "changed", None)
            if sig is not None and hasattr(sig, "connect"):
                sig.connect(self._on_config_changed)
                self._config_signals.append((sig, self._on_config_changed))
        except Exception as exc:  # noqa: BLE001
            logger.debug("Could not attach Rayforge config signal: %s", exc)

    def _on_config_changed(self, *args: Any, **kwargs: Any) -> None:
        _ = (args, kwargs)
        try:
            machine = self._get_machine_main()
            if machine is not self._attached_machine:
                self._attach_signals()
                self._notify(self._snapshot_on_main())
        except Exception as exc:  # noqa: BLE001
            logger.debug("Error handling Rayforge config change: %s", exc)

    def _get_machine_cmd_main(self) -> Any | None:
        return getattr(self._window, "machine_cmd", None)

    def _attach_signals(self) -> None:
        """Connect to Rayforge machine signals on the GTK main thread."""
        try:
            self._disconnect_machine_signals()
            machine = self._get_machine_main()
            self._attached_machine = machine
            if machine is None:
                return

            for sig_name in (
                "changed",
                "state_changed",
                "connection_status_changed",
                "pointer_alignment_changed",
            ):
                sig = getattr(machine, sig_name, None)
                if sig is not None and hasattr(sig, "connect"):
                    sig.connect(self._on_machine_event)
                    self._connected_signals.append((sig, self._on_machine_event))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not attach all Rayforge machine signals: %s", exc)

    def _disconnect_machine_signals(self) -> None:
        for sig, handler in self._connected_signals:
            try:
                if hasattr(sig, "disconnect"):
                    sig.disconnect(handler)
            except Exception:  # noqa: BLE001
                pass
        self._connected_signals.clear()

    def _on_machine_event(self, *args: Any, **kwargs: Any) -> None:
        _ = (args, kwargs)
        try:
            snapshot = self._snapshot_on_main()
            # Auto-reset crosshair/focus toggle states if machine enters RUN state.
            if snapshot.get("status") == "RUN":
                with self._lock:
                    self._focus_laser_on = False
                    for tid in list(self._toggle_states):
                        if "crosshair" in tid.lower():
                            self._toggle_states[tid] = False
                snapshot["toggle_states"] = dict(self._toggle_states)
                snapshot["focus_laser_enabled"] = False
            self._notify(snapshot)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Error broadcasting machine snapshot: %s", exc)

    def add_state_listener(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_state_listener(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def _notify(self, snapshot: dict[str, Any]) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(snapshot)
            except Exception:  # noqa: BLE001
                pass

    def _extract_macros_on_main(self, machine: Any) -> list[MacroInfo]:
        raw_macros = getattr(machine, "macros", None) or {}
        items = raw_macros.values() if isinstance(raw_macros, dict) else raw_macros
        result: list[MacroInfo] = []
        for m in items:
            uid = str(getattr(m, "uid", "") or "")
            name = str(getattr(m, "name", "") or "Macro")
            code_raw = getattr(m, "code", [])
            code = list(code_raw) if isinstance(code_raw, (list, tuple)) else [str(code_raw)]
            enabled = bool(getattr(m, "enabled", True))
            if uid:
                result.append(MacroInfo(uid=uid, name=name, code=code, enabled=enabled))
        return result

    def _extract_webcam_url_on_main(self, machine: Any) -> str:
        cameras = getattr(machine, "cameras", None) or []
        fallback = ""
        for cam in cameras:
            uri = ""
            cfg = getattr(cam, "source_config", None)
            if isinstance(cfg, dict):
                uri = str(cfg.get("uri") or cfg.get("url") or "").strip()
            if not uri:
                for attr in ("uri", "url", "device_id", "name"):
                    val = str(getattr(cam, attr, "") or "").strip()
                    if val.startswith(("http://", "https://")):
                        uri = val
                        break
            if uri.startswith(("http://", "https://")):
                if getattr(cam, "enabled", False):
                    return uri
                if not fallback:
                    fallback = uri
        return fallback

    def _snapshot_on_main(self) -> dict[str, Any]:
        machine = self._get_machine_main()
        if machine is not self._attached_machine:
            self._attach_signals()

        if machine is None:
            return {
                "machine_uid": "none",
                "machine_name": "No Machine",
                "connected": False,
                "status": "DISCONNECTED",
                "can_run_macros": False,
                "pointer_alignment_enabled": False,
                "focus_laser_enabled": False,
                "position": {"x": 0.0, "y": 0.0, "z": 0.0},
                "job_progress": None,
                "macros": [],
                "toggle_states": self.get_toggle_states(),
                "detected_webcam_url": "",
            }

        connected = bool(machine.is_connected()) if hasattr(machine, "is_connected") else False
        raw_status = getattr(getattr(machine, "device_state", None), "status", None)
        if raw_status is None:
            raw_status = getattr(machine, "device_status", None)
        status_name = getattr(raw_status, "name", str(raw_status or "UNKNOWN")).upper()
        if not connected:
            status_name = "DISCONNECTED"

        can_run = connected and status_name == "IDLE"
        pointer_on = bool(getattr(machine, "pointer_alignment_enabled", False))

        pos = {"x": 0.0, "y": 0.0, "z": 0.0}
        dev_state = getattr(machine, "device_state", None)
        if dev_state is not None:
            wpos = getattr(dev_state, "work_pos", None) or getattr(dev_state, "machine_pos", None)
            if isinstance(wpos, (list, tuple)) and len(wpos) >= 3:
                pos = {
                    "x": round(float(wpos[0] or 0.0), 3),
                    "y": round(float(wpos[1] or 0.0), 3),
                    "z": round(float(wpos[2] or 0.0), 3),
                }

        job_progress: dict[str, Any] | None = None
        cmd = self._get_machine_cmd_main()
        monitor = getattr(cmd, "current_monitor", None) if cmd is not None else None
        if monitor is not None:
            try:
                m_status = getattr(monitor, "status", None)
                if m_status is not None:
                    frac = getattr(m_status, "progress_fraction", None)
                    elapsed = getattr(m_status, "elapsed_seconds", None)
                    eta = getattr(m_status, "eta_seconds", None)
                    job_progress = {
                        "percent": round(float(frac) * 100.0, 1) if frac is not None else None,
                        "elapsed_seconds": round(float(elapsed), 1) if elapsed is not None else None,
                        "eta_seconds": round(float(eta), 1) if eta is not None else None,
                    }
            except Exception:  # noqa: BLE001
                pass

        macros = self._extract_macros_on_main(machine)
        return {
            "machine_uid": str(getattr(machine, "id", None) or getattr(machine, "uid", None) or "default"),
            "machine_name": str(getattr(machine, "name", "Rayforge Machine")),
            "connected": connected,
            "status": status_name,
            "can_run_macros": can_run,
            "pointer_alignment_enabled": pointer_on,
            "focus_laser_enabled": self._focus_laser_on,
            "position": pos,
            "job_progress": job_progress,
            "macros": [m.to_dict() for m in macros],
            "toggle_states": self.get_toggle_states(),
            "detected_webcam_url": self._extract_webcam_url_on_main(machine),
        }

    def get_snapshot(self) -> dict[str, Any]:
        return self._run_on_main(self._snapshot_on_main)

    def get_macros(self) -> list[MacroInfo]:
        def _fetch() -> list[MacroInfo]:
            machine = self._get_machine_main()
            return self._extract_macros_on_main(machine) if machine else []

        return self._run_on_main(_fetch)

    def get_toggle_states(self) -> dict[str, bool]:
        with self._lock:
            return dict(self._toggle_states)

    def set_toggle_state(self, tile_id: str, is_on: bool) -> None:
        with self._lock:
            self._toggle_states[tile_id] = bool(is_on)
        self._notify(self.get_snapshot())

    def execute_macro(self, macro_uid: str) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            macros = getattr(machine, "macros", None) or {}
            if isinstance(macros, dict) and macro_uid not in macros:
                raise ValueError(
                    f"Macro {macro_uid} not found on machine '{getattr(machine, 'name', '')}'"
                )
            cmd.execute_macro_by_uid(machine, macro_uid)

        self._run_on_main(_do)

    def jog(self, axis: str, distance: float) -> None:
        axis_upper = axis.upper()
        if axis_upper not in ("X", "Y", "Z"):
            raise ValueError(f"Invalid jog axis: {axis}")
        dist = float(distance)

        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            try:
                from raygeo.ops.axis import Axis

                axis_key: Any = getattr(Axis, axis_upper)
            except Exception:  # noqa: BLE001
                axis_key = axis_upper

            speed = (
                getattr(machine, "jog_speed", None)
                or getattr(getattr(machine, "speeds", None), "jog_speed", None)
                or 1000
            )
            cmd.jog(machine, {axis_key: dist}, int(speed))

        self._run_on_main(_do)

    def toggle_pointer_alignment(self) -> bool:
        def _do() -> bool:
            machine = self._get_machine_main()
            if machine is None:
                raise RuntimeError("No active Rayforge machine")
            new_val = not bool(getattr(machine, "pointer_alignment_enabled", False))
            if hasattr(machine, "set_pointer_alignment_enabled"):
                machine.set_pointer_alignment_enabled(new_val)
            else:
                machine.pointer_alignment_enabled = new_val
            return new_val

        val = self._run_on_main(_do)
        self._notify(self.get_snapshot())
        return val

    def toggle_focus_laser(self) -> bool:
        with self._lock:
            target = not self._focus_laser_on

        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            heads = getattr(machine, "heads", None) or []
            head = getattr(machine, "get_default_head", lambda: None)() or (heads[0] if heads else None)
            if head is None:
                raise RuntimeError("No laser head configured on active machine")
            if target:
                raw_pct = float(getattr(head, "focus_power_percent", 0.0) or 0.0)
                percent = (raw_pct / 100.0) if raw_pct > 0 else 0.02
            else:
                percent = 0.0
            cmd.set_focus_power(head, percent, machine=machine)

        self._run_on_main(_do)
        with self._lock:
            self._focus_laser_on = target
        self._notify(self.get_snapshot())
        return target

    def pointer_dry_run(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            doc_editor = getattr(self._window, "doc_editor", None)
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            task_mgr = getattr(doc_editor, "task_manager", None) if doc_editor else None
            if task_mgr is not None:
                task_mgr.add_coroutine(
                    lambda _ctx: cmd.send_job(machine, pointer_dry_run=True),
                    key="pointer-dry-run",
                )
            else:
                raise RuntimeError("Rayforge task manager is unavailable")

        self._run_on_main(_do)

    def move_to_origin(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            cmd.move_to(machine, 0.0, 0.0)

        self._run_on_main(_do)

    def zero_origin(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            doc_editor = getattr(self._window, "doc_editor", None)
            if machine is None:
                raise RuntimeError("No active Rayforge machine")
            task_mgr = getattr(doc_editor, "task_manager", None) if doc_editor else None
            if task_mgr is None:
                raise RuntimeError("Rayforge task manager is unavailable")
            if hasattr(machine, "set_work_origin_here"):
                task_mgr.add_coroutine(
                    lambda _ctx: machine.set_work_origin_here(),
                    key="pendant-zero-origin",
                )
            else:
                task_mgr.add_coroutine(
                    lambda _ctx: machine.run_raw("G92 X0 Y0 Z0"),
                    key="pendant-zero-origin",
                )

        self._run_on_main(_do)

    def clear_alarm(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            cmd.clear_alarm(machine)

        self._run_on_main(_do)

    def reconnect(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            doc_editor = getattr(self._window, "doc_editor", None)
            if machine is None:
                raise RuntimeError("No active Rayforge machine")
            task_mgr = getattr(doc_editor, "task_manager", None) if doc_editor else None

            async def _bounce(_ctx: Any) -> None:
                if hasattr(machine, "disconnect"):
                    await machine.disconnect()
                if hasattr(machine, "connect"):
                    await machine.connect()

            if task_mgr is not None:
                task_mgr.add_coroutine(_bounce, key="pendant-reconnect")
            else:
                raise RuntimeError("Rayforge task manager is unavailable")

        self._run_on_main(_do)

    def frame(self, outline: bool = False, overscan: bool = False) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            doc_editor = getattr(self._window, "doc_editor", None)
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            task_mgr = getattr(doc_editor, "task_manager", None) if doc_editor else None
            if task_mgr is not None:
                task_mgr.add_coroutine(
                    lambda _ctx: cmd.frame_job(
                        machine,
                        include_overscan=overscan,
                        outline=outline,
                    ),
                    key="frame-job",
                )
            else:
                cmd.frame_job(machine, include_overscan=overscan, outline=outline)

        self._run_on_main(_do)

    def home(self, axis: str = "all") -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            axis_arg: Any = None
            if axis.lower() in ("x", "y", "z"):
                try:
                    from raygeo.ops.axis import Axis

                    axis_arg = getattr(Axis, axis.upper())
                except Exception:  # noqa: BLE001
                    axis_arg = axis.upper()
            cmd.home(machine, axis_arg)

        self._run_on_main(_do)

    def send_job(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            doc_editor = getattr(self._window, "doc_editor", None)
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            if hasattr(cmd, "run_send_job"):
                cmd.run_send_job(machine)
            else:
                task_mgr = getattr(doc_editor, "task_manager", None) if doc_editor else None
                if task_mgr is not None:
                    task_mgr.add_coroutine(
                        lambda _ctx: cmd.send_job(machine),
                        key="send-job",
                    )
                else:
                    cmd.send_job(machine)

        self._run_on_main(_do)

    def pause_resume(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            if hasattr(cmd, "set_hold"):
                snap = self._snapshot_on_main()
                is_held = snap.get("status") == "HOLD"
                cmd.set_hold(machine, not is_held)
            elif hasattr(cmd, "toggle_pause"):
                cmd.toggle_pause(machine)

        self._run_on_main(_do)

    def cancel_job(self) -> None:
        def _do() -> None:
            machine = self._get_machine_main()
            cmd = self._get_machine_cmd_main()
            if machine is None or cmd is None:
                raise RuntimeError("No active Rayforge machine")
            cmd.cancel_job(machine)

        self._run_on_main(_do)

    def send_gcode(self, gcode: str) -> None:
        cleaned = "\n".join(line.strip() for line in gcode.splitlines() if line.strip())
        if not cleaned:
            raise ValueError("G-code command cannot be empty")

        def _do() -> None:
            machine = self._get_machine_main()
            doc_editor = getattr(self._window, "doc_editor", None)
            if machine is None:
                raise RuntimeError("No active Rayforge machine")
            task_mgr = getattr(doc_editor, "task_manager", None) if doc_editor else None
            if task_mgr is not None:
                task_mgr.add_coroutine(
                    lambda _ctx: machine.run_raw(cleaned),
                    key="pendant-raw-gcode",
                )
            else:
                raise RuntimeError("Rayforge task manager is unavailable")

        self._run_on_main(_do)

    def get_job_preview(self) -> tuple[bytes, str]:
        """Snapshot Rayforge's live canvas widget to PNG bytes on the GTK main thread."""
        def _do() -> bytes:
            import gi

            gi.require_version("Gtk", "4.0")
            gi.require_version("Graphene", "1.0")
            from gi.repository import Graphene, Gtk

            widget = getattr(self._window, "surface", None)
            if widget is None:
                raise RuntimeError("Rayforge canvas surface is unavailable")
            width = widget.get_width()
            height = widget.get_height()
            if width <= 0 or height <= 0:
                raise RuntimeError("Rayforge canvas is not currently visible")
            paintable = Gtk.WidgetPaintable.new(widget)
            snapshot = Gtk.Snapshot.new()
            paintable.snapshot(snapshot, width, height)
            node = snapshot.to_node()
            if node is None:
                raise RuntimeError("Rayforge canvas rendered nothing")
            native = widget.get_native()
            if native is None:
                raise RuntimeError("Rayforge canvas has no native surface")
            renderer = native.get_renderer()
            if renderer is None:
                raise RuntimeError("Rayforge canvas has no renderer")
            bounds = Graphene.Rect().init(0, 0, width, height)
            texture = renderer.render_texture(node, bounds)
            data = texture.save_to_png_bytes().get_data()
            if not data:
                raise RuntimeError("Failed to encode canvas snapshot")
            return bytes(data)

        return self._run_on_main(_do), "image/png"

    def get_octoprint_endpoint(self) -> tuple[str, str] | None:
        """Return (base_url, api_key) if the active machine uses OctoPrintDriver."""
        import json

        def _do() -> tuple[str, str] | None:
            machine = self._get_machine_main()
            if machine is None:
                return None
            driver_name = str(getattr(machine, "driver_name", "") or type(getattr(machine, "driver", None)).__name__)
            if "octoprint" not in driver_name.lower():
                return None
            args = getattr(machine, "driver_args", None) or {}
            host = str(args.get("host") or "").strip()
            if not host:
                return None
            port = int(args.get("port") or 80)
            path = str(args.get("path") or "/").strip("/")
            raw_key = args.get("api_key") or ""
            api_key = ""
            if isinstance(raw_key, str) and raw_key:
                try:
                    parsed = json.loads(raw_key)
                    if isinstance(parsed, dict):
                        api_key = str(parsed.get("api_key") or parsed.get("access_token") or "")
                    else:
                        api_key = raw_key
                except Exception:  # noqa: BLE001
                    api_key = raw_key.strip()
            prefix = f"/{path}" if path else ""
            base = f"http://{host}:{port}{prefix}" if port != 80 else f"http://{host}{prefix}"
            return base, api_key

        return self._run_on_main(_do)

    def detach(self) -> None:
        self._disconnect_machine_signals()
        for sig, handler in self._config_signals:
            try:
                if hasattr(sig, "disconnect"):
                    sig.disconnect(handler)
            except Exception:  # noqa: BLE001
                pass
        self._config_signals.clear()
        with self._lock:
            self._listeners.clear()
