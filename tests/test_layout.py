"""Tests for tile grid smart auto-layout, sanitization, and persistence."""

from pathlib import Path

from rayforge_pendant.layout import LayoutStore, build_default_layout, sanitize_layout
from rayforge_pendant.mock_server import ARTISAN_MOCK_MACROS


def test_smart_auto_layout_pairs_on_off_macros():
    layout = build_default_layout(ARTISAN_MOCK_MACROS)
    assert layout["columns"] == 4
    assert layout["jog_collapsed"] is False

    tiles = layout["tiles"]
    toggles = [t for t in tiles if t["kind"] == "toggle_macro"]
    assert len(toggles) == 2

    # Crosshair On/Off and Enclosure Fan On/Off should each be paired
    on_uids = {t["on_macro_uid"] for t in toggles}
    assert "9daf3e82-a630-408a-bf22-d0b3f7fd5392" in on_uids
    assert "3b77acef-1814-432e-9894-16ee2193bc56" in on_uids

    # Built-in Pointer, Frame, and Send Job tiles should be present on the unified grid
    builtins = {t["action"] for t in tiles if t["kind"] == "builtin"}
    assert {"toggle_pointer_alignment", "frame", "send_job"}.issubset(builtins)


def test_sanitize_layout_clamps_bounds_and_drops_invalid():
    raw = {
        "jog_collapsed": True,
        "tiles": [
            {
                "id": "t1",
                "kind": "macro",
                "macro_uid": "abc",
                "col": 10,
                "row": -5,
                "w": 9,
                "h": 0,
            },
            {
                "id": "bad",
                "kind": "unknown_kind",
                "col": 0,
                "row": 0,
            },
        ],
    }
    clean = sanitize_layout(raw)
    assert clean["jog_collapsed"] is True
    assert len(clean["tiles"]) == 1
    tile = clean["tiles"][0]
    assert tile["w"] == 4
    assert tile["h"] == 1
    assert tile["col"] == 0
    assert tile["row"] == 0


def test_layout_store_round_trip(tmp_path: Path):
    store = LayoutStore(data_dir=tmp_path)
    loaded = store.load("machine-1", ARTISAN_MOCK_MACROS)
    assert loaded["tiles"]

    loaded["jog_collapsed"] = True
    saved = store.save("machine-1", loaded)
    assert saved["jog_collapsed"] is True

    reloaded = store.load("machine-1", ARTISAN_MOCK_MACROS)
    assert reloaded["jog_collapsed"] is True
    assert len(reloaded["tiles"]) == len(saved["tiles"])


def test_layout_store_heals_stale_macro_uids(tmp_path: Path):
    from rayforge_pendant.layout import MacroInfo

    store = LayoutStore(data_dir=tmp_path)
    stale = {
        "columns": 4,
        "jog_collapsed": False,
        "tiles": [
            {
                "id": "t_park",
                "kind": "macro",
                "macro_uid": "stale-mock-uid",
                "label": "Park Head",
                "col": 0,
                "row": 0,
                "w": 1,
                "h": 2,
                "icon": "park",
                "color": "#f59e0b",
                "show_label": True,
            }
        ],
    }
    store.save("real-artisan", stale)

    real_macros = [
        MacroInfo("45372c8a-e578-4852-a478-8a175ff550da", "Park Head (Upper Right)", ["G90", "G53 G0 X380 Y380 F3000"])
    ]
    healed = store.load("real-artisan", real_macros)
    assert healed["tiles"][0]["macro_uid"] == "45372c8a-e578-4852-a478-8a175ff550da"
