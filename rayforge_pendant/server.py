"""Background aiohttp HTTP + WebSocket + Webcam Proxy server for Rayforge Web Pendant."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import threading
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import WSMsgType, web

from .bridge import MachineBridge
from .config import PendantSettings
from .layout import LayoutStore, MacroInfo

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"
START_TIMEOUT = 10.0
STOP_TIMEOUT = 5.0
WEBCAM_TIMEOUT = 5.0


class PendantHttpServer:
    """Runs the Web Pendant HTTP/WS server on a dedicated asyncio thread."""

    def __init__(
        self,
        bridge: MachineBridge,
        settings: PendantSettings,
        layout_store: LayoutStore | None = None,
        static_dir: Path | None = None,
    ):
        self._bridge = bridge
        self.settings = settings
        self._layout_store = layout_store or LayoutStore()
        self._static_dir = static_dir or STATIC_DIR

        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._runner: web.AppRunner | None = None
        self._client_session: aiohttp.ClientSession | None = None
        self._progress_task: asyncio.Task[None] | None = None
        self._ws_clients: set[web.WebSocketResponse] = set()
        self._started = threading.Event()
        self._error: BaseException | None = None

    @property
    def host(self) -> str:
        return self.settings.host

    @property
    def port(self) -> int:
        return self.settings.port

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def update_settings(self, settings: PendantSettings) -> None:
        """Update live settings (PIN / webcam URL take effect immediately)."""
        self.settings = settings
        self._broadcast_state_threadsafe()

    def create_app(self) -> web.Application:
        """Create and configure the aiohttp web.Application (also used in tests)."""
        app = web.Application(middlewares=[self._auth_middleware])
        app.router.add_get("/api/health", self._handle_health)
        app.router.add_get("/api/state", self._handle_get_state)
        app.router.add_put("/api/layout", self._handle_put_layout)
        app.router.add_post("/api/action", self._handle_action)
        app.router.add_get("/api/webcam", self._handle_webcam)
        app.router.add_get("/api/preview", self._handle_preview)
        app.router.add_get("/ws", self._handle_ws)
        app.router.add_get("/", self._handle_index)
        app.router.add_get("/{tail:.*}", self._handle_static)
        return app

    def start(self) -> None:
        """Start listening in a background daemon thread."""
        if self._thread is not None:
            return
        self._started.clear()
        self._error = None
        self._bridge.add_state_listener(self._on_bridge_state)
        self._thread = threading.Thread(
            target=self._run,
            name="rayforge-pendant-http",
            daemon=True,
        )
        self._thread.start()
        if not self._started.wait(timeout=START_TIMEOUT):
            self._bridge.remove_state_listener(self._on_bridge_state)
            self._thread = None
            raise RuntimeError("Web Pendant server did not start in time")
        if self._error is not None:
            err = self._error
            self._bridge.remove_state_listener(self._on_bridge_state)
            self._thread = None
            raise err

    def stop(self) -> None:
        """Stop the server and join the background thread cleanly."""
        self._bridge.remove_state_listener(self._on_bridge_state)
        loop = self._loop
        if loop is None or loop.is_closed():
            self._thread = None
            return

        async def _cleanup() -> None:
            if self._progress_task is not None:
                self._progress_task.cancel()
                try:
                    await self._progress_task
                except asyncio.CancelledError:
                    pass
                self._progress_task = None
            for ws in list(self._ws_clients):
                try:
                    await ws.close(code=1001, message=b"Server shutting down")
                except Exception:  # noqa: BLE001
                    pass
            self._ws_clients.clear()
            if self._client_session is not None and not self._client_session.closed:
                await self._client_session.close()
            if self._runner is not None:
                await self._runner.cleanup()

        try:
            fut = asyncio.run_coroutine_threadsafe(_cleanup(), loop)
            fut.result(timeout=STOP_TIMEOUT)
        except Exception:  # noqa: BLE001
            logger.warning("Web Pendant server did not shut down cleanly")

        loop.call_soon_threadsafe(loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=STOP_TIMEOUT)
        self._runner = None
        self._client_session = None
        self._thread = None
        self._loop = None
        logger.info("Web Pendant server stopped")

    def _run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        try:
            loop.run_until_complete(self._start_app())
        except BaseException as exc:  # noqa: BLE001
            self._error = exc
            self._started.set()
            loop.close()
            return
        self._started.set()
        loop.run_forever()
        loop.close()

    async def _start_app(self) -> None:
        app = self.create_app()
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, self.settings.host, self.settings.port)
        await site.start()
        self._runner = runner
        self._progress_task = asyncio.create_task(self._poll_job_progress_loop())
        addresses = runner.addresses
        if addresses:
            self.settings.port = addresses[0][1]
        logger.info(
            "Rayforge Web Pendant listening on http://%s:%s",
            self.settings.host,
            self.settings.port,
        )

    def _is_authorized(self, request: web.Request) -> bool:
        expected = self.settings.pin
        if not expected:
            return True
        provided = (
            request.headers.get("X-Pendant-Token")
            or request.query.get("token")
            or ""
        )
        return hmac.compare_digest(provided, expected)

    @web.middleware
    async def _auth_middleware(
        self,
        request: web.Request,
        handler: Any,
    ) -> web.StreamResponse:
        path = request.path
        # Static assets and /api/health are always accessible so the PWA can show the PIN gate.
        if path.startswith("/api/") and path != "/api/health":
            if not self._is_authorized(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
        elif path == "/ws":
            if not self._is_authorized(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
        return await handler(request)

    def _effective_webcam_url(self, snapshot: dict[str, Any] | None = None) -> str:
        if self.settings.webcam_url:
            return self.settings.webcam_url
        snap = snapshot if snapshot is not None else self._bridge.get_snapshot()
        return str(snap.get("detected_webcam_url") or "").strip()

    def _full_payload(self, snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
        snap = snapshot if snapshot is not None else self._bridge.get_snapshot()
        macros = [
            MacroInfo(
                uid=m["uid"],
                name=m["name"],
                code=m.get("code", []),
                enabled=m.get("enabled", True),
            )
            for m in snap.get("macros", [])
        ]
        layout = self._layout_store.load(snap.get("machine_uid", "default"), macros)
        return {
            "state": snap,
            "layout": layout,
            "webcam_enabled": bool(self._effective_webcam_url(snap)),
            "auth_required": bool(self.settings.pin),
        }

    def _on_bridge_state(self, snapshot: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        payload = self._full_payload(snapshot)
        asyncio.run_coroutine_threadsafe(
            self._broadcast({"type": "state_update", **payload}),
            loop,
        )

    def _broadcast_state_threadsafe(self) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            payload = self._full_payload()
        except Exception:  # noqa: BLE001
            return
        asyncio.run_coroutine_threadsafe(
            self._broadcast({"type": "state_update", **payload}),
            loop,
        )

    async def _fetch_octoprint_progress(self) -> dict[str, Any] | None:
        endpoint = await asyncio.to_thread(self._bridge.get_octoprint_endpoint)
        if endpoint is None:
            return None
        base_url, api_key = endpoint
        if self._client_session is None or self._client_session.closed:
            timeout = aiohttp.ClientTimeout(total=None, sock_connect=2.0, sock_read=3.0)
            self._client_session = aiohttp.ClientSession(timeout=timeout)
        headers = {"X-Api-Key": api_key} if api_key else {}
        try:
            async with self._client_session.get(f"{base_url}/api/job", headers=headers) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                prog = data.get("progress") or {}
                comp = prog.get("completion")
                elapsed = prog.get("printTime")
                eta = prog.get("printTimeLeft")
                if comp is None and elapsed is None and eta is None:
                    return None
                return {
                    "percent": round(float(comp), 1) if comp is not None else None,
                    "elapsed_seconds": round(float(elapsed), 1) if elapsed is not None else None,
                    "eta_seconds": round(float(eta), 1) if eta is not None else None,
                }
        except Exception:  # noqa: BLE001
            return None

    async def _poll_job_progress_loop(self) -> None:
        """Periodically broadcast live job progress while a job is running/held."""
        while True:
            await asyncio.sleep(1.5)
            if not self._ws_clients:
                continue
            try:
                snap = await asyncio.to_thread(self._bridge.get_snapshot)
                if snap.get("status") not in ("RUN", "HOLD"):
                    continue
                jp = snap.get("job_progress")
                if not jp or jp.get("percent") is None:
                    octo_jp = await self._fetch_octoprint_progress()
                    if octo_jp is not None:
                        snap = {**snap, "job_progress": octo_jp}
                payload = self._full_payload(snap)
                await self._broadcast({"type": "state_update", **payload})
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                pass

    async def _broadcast(self, message: dict[str, Any]) -> None:
        if not self._ws_clients:
            return
        raw = json.dumps(message)
        stale: list[web.WebSocketResponse] = []
        for ws in list(self._ws_clients):
            try:
                await ws.send_str(raw)
            except Exception:  # noqa: BLE001
                stale.append(ws)
        for ws in stale:
            self._ws_clients.discard(ws)

    async def _handle_health(self, request: web.Request) -> web.Response:
        _ = request
        return web.json_response(
            {
                "ok": True,
                "service": "rayforge-pendant",
                "auth_required": bool(self.settings.pin),
                "webcam_enabled": bool(self._effective_webcam_url()),
            }
        )

    async def _handle_get_state(self, request: web.Request) -> web.Response:
        _ = request
        return web.json_response(self._full_payload())

    async def _handle_put_layout(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except (json.JSONDecodeError, ValueError):
            return web.json_response({"error": "Invalid JSON"}, status=400)

        snap = self._bridge.get_snapshot()
        machine_uid = snap.get("machine_uid", "default")
        try:
            saved = self._layout_store.save(machine_uid, body)
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)

        await self._broadcast({"type": "layout_update", "layout": saved})
        return web.json_response({"ok": True, "layout": saved})

    async def _dispatch_action(self, body: dict[str, Any]) -> dict[str, Any]:
        action_type = str(body.get("type") or "")

        if action_type == "macro":
            uid = str(body.get("macro_uid") or "")
            if not uid:
                raise ValueError("Missing macro_uid")
            self._bridge.execute_macro(uid)
            return {"ok": True}

        if action_type == "toggle_macro":
            tile_id = str(body.get("tile_id") or "")
            on_uid = str(body.get("on_macro_uid") or "")
            off_uid = str(body.get("off_macro_uid") or "")
            if not tile_id or not on_uid or not off_uid:
                raise ValueError("Missing toggle_macro fields")
            current = self._bridge.get_toggle_states().get(tile_id, False)
            target = not current
            self._bridge.execute_macro(on_uid if target else off_uid)
            self._bridge.set_toggle_state(tile_id, target)
            return {"ok": True, "is_on": target}

        if action_type == "jog":
            axis = str(body.get("axis") or "")
            distance = float(body.get("distance", 0))
            self._bridge.jog(axis, distance)
            return {"ok": True}

        if action_type == "builtin":
            name = str(body.get("action") or "")
            if name == "toggle_pointer_alignment":
                new_val = self._bridge.toggle_pointer_alignment()
                return {"ok": True, "pointer_alignment_enabled": new_val}
            if name == "toggle_focus_laser":
                new_val = self._bridge.toggle_focus_laser()
                return {"ok": True, "focus_laser_enabled": new_val}
            if name == "frame":
                self._bridge.frame(outline=False, overscan=False)
                return {"ok": True}
            if name == "frame_outline":
                self._bridge.frame(outline=True, overscan=False)
                return {"ok": True}
            if name == "frame_overscan":
                self._bridge.frame(outline=False, overscan=True)
                return {"ok": True}
            if name == "frame_outline_overscan":
                self._bridge.frame(outline=True, overscan=True)
                return {"ok": True}
            if name == "pointer_dry_run":
                self._bridge.pointer_dry_run()
                return {"ok": True}
            if name == "home_all":
                self._bridge.home("all")
                return {"ok": True}
            if name in ("home_x", "home_y", "home_z"):
                self._bridge.home(name.split("_")[1])
                return {"ok": True}
            if name == "move_to_origin":
                self._bridge.move_to_origin()
                return {"ok": True}
            if name == "zero_origin":
                self._bridge.zero_origin()
                return {"ok": True}
            if name == "clear_alarm":
                self._bridge.clear_alarm()
                return {"ok": True}
            if name == "reconnect":
                self._bridge.reconnect()
                return {"ok": True}
            if name == "send_job":
                self._bridge.send_job()
                return {"ok": True}
            if name == "pause_resume":
                self._bridge.pause_resume()
                return {"ok": True}
            if name == "cancel_job":
                self._bridge.cancel_job()
                return {"ok": True}
            raise ValueError(f"Unknown builtin action: {name}")

        if action_type == "stop":
            self._bridge.cancel_job()
            return {"ok": True}

        if action_type == "gcode":
            command = str(body.get("command") or "").strip()
            if not command:
                raise ValueError("G-code command cannot be empty")
            self._bridge.send_gcode(command)
            return {"ok": True}

        raise ValueError(f"Unknown action type: {action_type}")

    async def _handle_action(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except (json.JSONDecodeError, ValueError):
            return web.json_response({"error": "Invalid JSON"}, status=400)

        if not isinstance(body, dict):
            return web.json_response({"error": "Body must be a JSON object"}, status=400)

        try:
            result = await self._dispatch_action(body)
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Action execution failed: %s", exc)
            return web.json_response({"error": str(exc)}, status=500)

        return web.json_response(result)

    async def _handle_webcam(self, request: web.Request) -> web.StreamResponse:
        url = self._effective_webcam_url()
        if not url:
            return web.json_response({"error": "Webcam not configured"}, status=404)

        want_snapshot = request.query.get("snapshot") == "1"

        if self._client_session is None or self._client_session.closed:
            timeout = aiohttp.ClientTimeout(total=None, sock_connect=3.0, sock_read=6.0)
            self._client_session = aiohttp.ClientSession(timeout=timeout)

        try:
            async with self._client_session.get(url) as upstream:
                if upstream.status != 200:
                    return web.json_response(
                        {"error": f"Webcam upstream returned {upstream.status}"},
                        status=502,
                    )
                content_type = upstream.headers.get("Content-Type", "image/jpeg")
                # Plain image snapshot: return immediately.
                if "multipart" not in content_type.lower():
                    data = await upstream.read()
                    return web.Response(
                        body=data,
                        content_type=content_type.split(";")[0],
                        headers={"Cache-Control": "no-store"},
                    )
                # Single JPEG frame extracted from MJPEG stream (reliable on iOS Safari).
                if want_snapshot:
                    buf = bytearray()
                    async for chunk in upstream.content.iter_chunked(16384):
                        buf.extend(chunk)
                        start = buf.find(b"\xff\xd8")
                        if start != -1:
                            end = buf.find(b"\xff\xd9", start + 2)
                            if end != -1:
                                return web.Response(
                                    body=bytes(buf[start : end + 2]),
                                    content_type="image/jpeg",
                                    headers={"Cache-Control": "no-store"},
                                )
                        if len(buf) > 2 * 1024 * 1024:
                            break
                    return web.json_response(
                        {"error": "Could not read JPEG frame from webcam stream"},
                        status=502,
                    )
                # Raw MJPEG passthrough when snapshot=1 is not requested.
                resp = web.StreamResponse(
                    status=200,
                    headers={
                        "Content-Type": content_type,
                        "Cache-Control": "no-store",
                    },
                )
                await resp.prepare(request)
                async for chunk in upstream.content.iter_chunked(16384):
                    await resp.write(chunk)
                return resp
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            return web.json_response(
                {"error": f"Webcam unreachable: {exc}"},
                status=503,
            )

    async def _handle_preview(self, request: web.Request) -> web.Response:
        _ = request
        try:
            data, content_type = await asyncio.to_thread(self._bridge.get_job_preview)
            return web.Response(
                body=data,
                content_type=content_type,
                headers={"Cache-Control": "no-store"},
            )
        except Exception as exc:  # noqa: BLE001
            return web.json_response(
                {"error": f"Job preview unavailable: {exc}"},
                status=503,
            )

    async def _handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=25.0)
        await ws.prepare(request)
        self._ws_clients.add(ws)
        try:
            await ws.send_str(json.dumps({"type": "state_update", **self._full_payload()}))
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                    except json.JSONDecodeError:
                        await ws.send_str(json.dumps({"type": "error", "error": "Invalid JSON"}))
                        continue
                    if isinstance(data, dict) and data.get("type") == "ping":
                        await ws.send_str(json.dumps({"type": "pong"}))
                    elif isinstance(data, dict):
                        try:
                            res = await self._dispatch_action(data)
                            await ws.send_str(json.dumps({"type": "action_result", **res}))
                        except Exception as exc:  # noqa: BLE001
                            await ws.send_str(json.dumps({"type": "error", "error": str(exc)}))
                elif msg.type == WSMsgType.ERROR:
                    logger.debug("WebSocket error: %s", ws.exception())
        finally:
            self._ws_clients.discard(ws)
        return ws

    async def _handle_index(self, request: web.Request) -> web.StreamResponse:
        _ = request
        index_path = self._static_dir / "index.html"
        if index_path.exists():
            return web.FileResponse(index_path)
        return web.Response(
            text=(
                "Rayforge Web Pendant UI has not been built yet. "
                "Run `cd web && npm install && npm run build`."
            ),
            content_type="text/plain",
            status=503,
        )

    async def _handle_static(self, request: web.Request) -> web.StreamResponse:
        rel = request.match_info.get("tail", "").lstrip("/")
        if rel:
            candidate = (self._static_dir / rel).resolve()
            static_root = self._static_dir.resolve()
            if str(candidate).startswith(str(static_root)) and candidate.is_file():
                return web.FileResponse(candidate)
        return await self._handle_index(request)
