"""Tests for the aiohttp HTTP/WebSocket server, PIN auth, and action dispatch."""

from __future__ import annotations

import asyncio
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from rayforge_pendant.config import PendantSettings
from rayforge_pendant.layout import LayoutStore
from rayforge_pendant.mock_server import MockMachineBridge
from rayforge_pendant.server import PendantHttpServer


def _run(coro):
    return asyncio.run(coro)


def test_health_state_actions_and_layout_sync(tmp_path: Path):
    async def scenario():
        bridge = MockMachineBridge()
        server = PendantHttpServer(
            bridge=bridge,
            settings=PendantSettings(port=0, pin="", webcam_url=""),
            layout_store=LayoutStore(data_dir=tmp_path),
        )
        app = server.create_app()
        async with TestClient(TestServer(app)) as client:
            # 1. Health check
            resp = await client.get("/api/health")
            assert resp.status == 200
            health = await resp.json()
            assert health["ok"] is True
            assert health["auth_required"] is False

            # 2. Initial state & smart layout
            resp = await client.get("/api/state")
            assert resp.status == 200
            data = await resp.json()
            assert data["state"]["machine_name"] == "Demo Laser (Mock)"
            assert len(data["layout"]["tiles"]) > 0

            # 3. Jog action
            resp = await client.post("/api/action", json={"type": "jog", "axis": "X", "distance": 10})
            assert resp.status == 200
            assert ("jog", ("X", 10.0)) in bridge.action_log

            # 4. Toggle macro flips state twice
            toggle_payload = {
                "type": "toggle_macro",
                "tile_id": "tile_toggle_crosshair",
                "on_macro_uid": "9daf3e82-a630-408a-bf22-d0b3f7fd5392",
                "off_macro_uid": "beefe0e0-9fbc-48a7-b4cf-cbf038ac2c61",
            }
            r1 = await client.post("/api/action", json=toggle_payload)
            assert (await r1.json())["is_on"] is True
            r2 = await client.post("/api/action", json=toggle_payload)
            assert (await r2.json())["is_on"] is False

            # 5. Builtin pointer alignment + Send Job + STOP
            r_ptr = await client.post(
                "/api/action",
                json={"type": "builtin", "action": "toggle_pointer_alignment"},
            )
            assert (await r_ptr.json())["pointer_alignment_enabled"] is True

            r_send = await client.post(
                "/api/action",
                json={"type": "builtin", "action": "send_job"},
            )
            assert r_send.status == 200
            assert bridge.get_snapshot()["status"] == "RUN"

            r_stop = await client.post("/api/action", json={"type": "stop"})
            assert r_stop.status == 200
            assert bridge.get_snapshot()["status"] == "IDLE"

            # 5b. Raw G-code command action
            r_gcode_empty = await client.post("/api/action", json={"type": "gcode", "command": "   "})
            assert r_gcode_empty.status == 400
            r_gcode = await client.post("/api/action", json={"type": "gcode", "command": "G92 X0 Y0"})
            assert r_gcode.status == 200
            assert ("gcode", "G92 X0 Y0") in bridge.action_log

            # 5c. Additional builtin actions
            r_focus = await client.post("/api/action", json={"type": "builtin", "action": "toggle_focus_laser"})
            assert (await r_focus.json())["focus_laser_enabled"] is True
            for action in ("pointer_dry_run", "move_to_origin", "zero_origin", "clear_alarm", "reconnect"):
                r = await client.post("/api/action", json={"type": "builtin", "action": action})
                assert r.status == 200

            # 6. PUT layout + WebSocket broadcast
            async with client.ws_connect("/ws") as ws:
                init_msg = await ws.receive_json()
                assert init_msg["type"] == "state_update"

                new_layout = dict(data["layout"], jog_collapsed=True)
                r_put = await client.put("/api/layout", json=new_layout)
                assert r_put.status == 200

                ws_msg = await ws.receive_json()
                assert ws_msg["type"] == "layout_update"
                assert ws_msg["layout"]["jog_collapsed"] is True

            # 7. Unconfigured webcam returns 404; job preview returns 200 image
            r_cam = await client.get("/api/webcam")
            assert r_cam.status == 404

            r_prev = await client.get("/api/preview")
            assert r_prev.status == 200
            assert r_prev.content_type.startswith("image/")
            assert len(await r_prev.read()) > 50

        bridge.detach()

    _run(scenario())


def test_optional_pin_auth_enforced(tmp_path: Path):
    async def scenario():
        bridge = MockMachineBridge()
        server = PendantHttpServer(
            bridge=bridge,
            settings=PendantSettings(port=0, pin="4321"),
            layout_store=LayoutStore(data_dir=tmp_path),
        )
        app = server.create_app()
        async with TestClient(TestServer(app)) as client:
            # Health remains open
            resp = await client.get("/api/health")
            assert resp.status == 200
            assert (await resp.json())["auth_required"] is True

            # Missing or wrong PIN -> 401
            assert (await client.get("/api/state")).status == 401
            assert (
                await client.get("/api/state", headers={"X-Pendant-Token": "wrong"})
            ).status == 401

            # Header token -> 200
            assert (
                await client.get("/api/state", headers={"X-Pendant-Token": "4321"})
            ).status == 200

            # Query param token -> 200
            assert (await client.get("/api/state?token=4321")).status == 200
            assert (await client.get("/api/preview")).status == 401
            assert (await client.get("/api/preview?token=4321")).status == 200

        bridge.detach()

    _run(scenario())
