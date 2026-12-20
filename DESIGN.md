# Technical Design & Rayforge Addon Reference

Notes gathered from `rayforge-org/rayforge` (`1.15.0-beta5`) so a fresh session can start implementing immediately.

## 1. Rayforge Addon Packaging (`rayforge-addon.yaml`)

Custom addons live in `~/Library/Application Support/rayforge/addons/<addon-dir>/` (or symlinked there during development).

Minimal manifest format (from `rayforge/builtin_addons/rayforge-addon-laser/rayforge-addon.yaml`):
```yaml
name: rayforge_pendant
display_name: "Macro Dock & Touch Pendant"
description: "One-click macro buttons inside Rayforge and a local Wi-Fi touch pendant"
api_version: 27
author:
  name: "cfaber"
provides:
  frontend: "rayforge_pendant.frontend"
license:
  name: "MIT"
```

## 2. Available `pluggy` Hooks (`rayforge/core/hooks.py`)

Implement `@hookimpl` functions in `rayforge_pendant/frontend.py`:
- `rayforge_init(context)` — called when `RayforgeContext` is initialized; good place to wire listeners or start background services.
- `register_actions(action_registry)` — register menu/toolbar actions (e.g., toggle floating Macro Dock / open Pendant URL / QR code).
- `register_settings_pages(settings_page_registry)` — optional Preferences page (port, enable/disable web pendant, webcam URL, PIN/auth).
- `register_services(service_registry)` — register background services managed by Rayforge.
- `register_unloads(unload_registry)` — **important:** register a teardown callback (`unload_registry.register("rayforge_pendant", _teardown)`) to stop the HTTP/WebSocket server and disconnect signals cleanly when the addon is disabled or Rayforge exits.

## 3. Key Rayforge Internal APIs to Target

- **Active machine & macros:**
  - `machine = context.config.machine`
  - `machine.macros` (`dict[str, Macro]`, each has `.uid`, `.name`, `.code`, `.enabled`)
  - Signals: `machine.changed`, `machine.state_changed`, `machine.connection_status_changed`, `machine.pointer_alignment_changed`
- **Executing actions (via `MainWindow.machine_cmd`):**
  - `machine_cmd.execute_macro_by_uid(machine, macro_uid)`
  - `machine_cmd.frame_job(machine, include_overscan=..., outline=...)`
  - `machine_cmd.send_job(machine)`
  - `machine_cmd.cancel_job(machine)`
  - `machine_cmd.jog(machine, ...)`
  - `machine.set_pointer_alignment_enabled(bool)`
- **Macro sensitivity rule (`mainwindow.py`):**
  - Macros are runnable when `machine.is_connected()` and `device_status == DeviceStatus.IDLE` and no job/task is active.

## 4. Critical Thread-Safety Rule (GTK4)

> **Never call GTK4 / `Gio.SimpleAction` / widget methods directly from an `asyncio` or HTTP server thread!**
> (See [rayforge#999](https://github.com/rayforge-org/rayforge/issues/999): off-main-thread `GAction.set_enabled()` causes a `SIGSEGV` in `gtk_action_muxer_action_enabled_changed`.)

All requests arriving from the local web pendant server **must** marshal UI/action invocations onto the GTK main loop using `GLib.idle_add(...)` (returning `GLib.SOURCE_REMOVE`), and read thread-safe snapshots for status responses.

## 5. Current Snapmaker Artisan Macros & Workflow Context

The user's active Artisan profile (`2f6a259c-d50c-4563-bba6-0d9518211f7b.yaml`) defines these macros (all should appear automatically in both the desktop dock and touch pendant):
1. `Crosshair On - 40W Diode Laser` (`M2000 L13 P1`)
2. `Crosshair Off - 40W Diode Laser` (`M2000 L13 P0`)
3. `Zero Origin at Crosshair` (`G92 X21.6 Y0 Z0` — 40W crosshair is `21.6 mm` left of nozzle)
4. `Zero Origin Here` (`G92 X0 Y0 Z0`)
5. `Enclosure Fan On` (`M2000 W2 P100`)
6. `Enclosure Fan Off` (`M2000 W2 P0`)
7. `Park Head (Upper Right)` (`G90` / `G53 G0 X380 Y380 F3000`)
8. `Return to Origin (Crosshair)` (`G90` / `G0 X21.6 Y0 F3000`)

**Safety & iPhone 15 Pro Max UX considerations for the touch pendant:**
- **iPhone 15 Pro Max (`430 × 932 pt` portrait) Safari PWA optimization:**
  - Full-screen Home Screen app meta tags (`apple-mobile-web-app-capable`, `apple-mobile-web-app-status-bar-style="black-translucent"`, `viewport-fit=cover`, manifest + touch icon).
  - Respect Dynamic Island (`env(safe-area-inset-top)`) and bottom home bar (`env(safe-area-inset-bottom)`).
  - Disable double-tap zoom / 300 ms delay (`touch-action: manipulation`, `-webkit-user-select: none`) so rapid jogging taps never zoom the page.
  - Generous `≥ 48–56 pt` hit targets arranged for one-handed thumb reach, with a sticky bottom **STOP** bar and high-contrast dark theme for workshop visibility.
- Keep **Send Job** behind a two-step confirm / hold-to-start so an accidental pocket tap can't fire the 40W laser.
- Keep **STOP** always visible, large, and single-tap.
- Bind to LAN with optional simple PIN or shared token if desired; remember `WORKFLOW_START` unlocks (`M2000 L1 P0`) and `WORKFLOW_END` / OctoPrint cancel re-locks (`M2000 L1 P1`).

## 6. UI Direction & Customizable Tile Grid Data Model

### Chosen UI Direction
- **Primary view:** **Concept A** (`mockups/mockup_a_all_in_one.jpg`), with a **collapsible/expandable X/Y/Z Jog panel** so users can fold jogging away to maximize the tile grid.
- **Edit mode:** **Concept B** (`mockups/mockup_b_grid_edit_mode.jpg`), with a 4-column dashed grid, drag/drop reorder, delete badges, resize grips, and bottom inspector sheet.
- **Sticky safety bar:** Always-visible bottom red **STOP** button above the iPhone 15 Pro Max home indicator.

### Tile Data Model (`layout_<machine_uid>.json`)

Supports three tile kinds (`macro`, `toggle_macro`, and `builtin`) so raw macros, ON/OFF macro pairs, and built-in Rayforge features all share the same resizable grid across desktop and mobile:

```json
{
  "columns": 4,
  "jog_collapsed": false,
  "tiles": [
    {
      "id": "tile_zero_crosshair",
      "kind": "macro",
      "macro_uid": "ae986c41-25d0-483f-9fe5-e3804764613b",
      "col": 0, "row": 0, "w": 2, "h": 1,
      "icon": "crosshair-zero",
      "color": "#38bdf8",
      "show_label": true
    },
    {
      "id": "tile_crosshair_toggle",
      "kind": "toggle_macro",
      "on_macro_uid": "9daf3e82-a630-408a-bf22-d0b3f7fd5392",
      "off_macro_uid": "beefe0e0-9fbc-48a7-b4cf-cbf038ac2c61",
      "col": 2, "row": 0, "w": 1, "h": 1,
      "show_label": false,
      "on_state":  { "icon": "crosshair",     "color": "#ef4444", "label": "Crosshair On" },
      "off_state": { "icon": "crosshair-off", "color": "#475569", "label": "Crosshair Off" }
    },
    {
      "id": "tile_fan_toggle",
      "kind": "toggle_macro",
      "on_macro_uid": "3b77acef-1814-432e-9894-16ee2193bc56",
      "off_macro_uid": "4d957d1d-97af-48a5-a58f-e3e2d1cb2021",
      "col": 3, "row": 0, "w": 1, "h": 1,
      "show_label": true,
      "on_state":  { "icon": "fan-spin", "color": "#14b8a6", "label": "Fan On" },
      "off_state": { "icon": "fan",      "color": "#475569", "label": "Fan Off" }
    },
    {
      "id": "tile_pointer_align",
      "kind": "builtin",
      "action": "toggle_pointer_alignment",
      "col": 0, "row": 1, "w": 1, "h": 1,
      "show_label": true,
      "on_state":  { "icon": "pointer-dots", "color": "#38bdf8", "label": "Pointer" },
      "off_state": { "icon": "pointer-dots", "color": "#475569", "label": "Pointer" }
    },
    {
      "id": "tile_frame",
      "kind": "builtin",
      "action": "frame",
      "col": 1, "row": 1, "w": 1, "h": 1,
      "icon": "frame",
      "color": "#a855f7",
      "show_label": true
    }
  ]
}
```

### Supported Built-in Actions (`kind: "builtin"`)
- `toggle_pointer_alignment` (state synced directly with `machine.pointer_alignment_enabled`)
- `frame`, `frame_outline`, `frame_overscan`, `frame_outline_overscan`
- `home_all`, `home_x`, `home_y`, `home_z`
- `send_job` (with two-step confirm / hold-to-start safety guard), `pause_resume`, `cancel_job`

### Edit-Mode Operations
- **Add / Remove** tiles (single macro, composite ON/OFF toggle macro, or built-in Rayforge action) without deleting underlying Rayforge macros.
- **Reorder** via drag-and-drop (or touch-friendly move arrows) with grid collision handling.
- **Resize** directly via each tile's **draggable corner grip**, snapping to any `w × h` grid span up to `4×4` (no preset size-selector buttons needed in the inspector).
- **Customize** icon, accent color, and `show_label`—with separate **ON** and **OFF** state tabs in the inspector for `toggle_macro` and stateful `builtin` tiles.
- *(Nice-to-have)* Auto-reset the crosshair toggle tile's state to OFF when `job_started` fires (since `WORKFLOW_START` runs `M2000 L13 P0`).

## 7. Suggested First Steps in a Fresh Session
1. Inspect `rayforge/ui_gtk/doceditor/bottom_panel.py` and `rayforge/builtin_addons/` in `rayforge-org/rayforge` to confirm the cleanest way to inject a Macros tab/panel into the bottom panel (or open a floating `Adw.Window`).
2. Scaffold `rayforge-addon.yaml` + `rayforge_pendant/frontend.py`, symlink into `~/Library/Application Support/rayforge/addons/rayforge-pendant`, and verify hot-loading in Rayforge.
3. Build Phase 1 (desktop macro buttons), then Phase 2 (embedded `aiohttp` or stdlib HTTP/WS server + single-file responsive touch HTML UI).
