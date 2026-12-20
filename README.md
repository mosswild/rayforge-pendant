# Rayforge Web Pendant

A custom **Rayforge (`1.15.0-beta5+`) addon** that serves a touch-friendly local Wi-Fi web pendant (PWA) directly from Rayforge—open it on your phone whenever you walk over to the laser (no dedicated device or native app install required), or leave it running on a tablet or desktop browser.

## Why a Rayforge Addon?
Rayforge's built-in **Machine → Macros** submenu buries frequently used laser workflow commands (`Crosshair On/Off`, `Zero Origin at Crosshair`, `Enclosure Fan On/Off`, `Park Head`, `Return to Origin`) several clicks deep. Keeping the pendant inside a **Rayforge addon** keeps Rayforge as the **single source of truth**:
- Reads macros and live status directly from the active Rayforge machine profile (`machine.macros`).
- Triggers native Rayforge actions (**Pointer Alignment**, **Frame**, **Frame Outline**, **Home**, **Send Job**, **Pause/Resume**, **Jog**, **STOP**) cleanly on the GTK main loop (`GLib.idle_add`).
- Uses Rayforge's bundled `aiohttp` with **zero extra Python dependencies**.

## Features
- **Unified 4-Column Tile Grid:** Single macros, composite **ON/OFF toggle macros** (auto-paired on first run for matching `On`/`Off` macros), and built-in Rayforge actions all live together on the same grid.
- **Live Edit Mode:** Drag-to-reorder, draggable corner resize grips (up to `4×4`), add/remove tiles, and a bottom inspector sheet for icons, accent colors, label visibility, and separate **ON / OFF** visual states—persisted per machine and live-synced across devices over WebSockets.
- **Workshop Safety:**
  - **Tap-only X/Y/Z jogging** (`0.1`, `1`, `10`, `100 mm`) inside a collapsible panel (prevents runaway buffered moves over Wi-Fi).
  - **1.2s press-and-hold confirmation** on `Send Job`.
  - Always-visible sticky red **STOP** bar above the iPhone home indicator.
- **Optional Webcam & PIN:** Configure an OctoPrint webcam snapshot/MJPEG URL (proxied through the addon) and/or an optional LAN access PIN in **Rayforge Preferences → Web Pendant**.
- **QR Code Quick-Connect:** Open **Tools → Web Pendant & QR Code...** in Rayforge to scan the URL (and token, if enabled) directly from your phone camera.

## Quick Start

### 1. Install into Rayforge (macOS)
```bash
chmod +x scripts/install-dev.sh
./scripts/install-dev.sh
```
This builds the React + TypeScript + Vite bundle into `rayforge_pendant/static/` and symlinks the repo into `~/Library/Application Support/rayforge/addons/rayforge-pendant`. Restart Rayforge and open **Tools → Web Pendant & QR Code...**.

### 2. Develop & Test Without Rayforge (Standalone Mock Mode)
```bash
# Terminal 1: Mock backend preloaded with Snapmaker Artisan macros
python3 -m rayforge_pendant.mock_server --port 8765

# Terminal 2 (optional): Vite HMR dev server proxied to :8765
cd web && npm run dev
```

### 3. Run Automated Tests
```bash
pytest tests/
cd web && npm run build
```

## Target Environment
- **Host:** macOS, Rayforge `1.15.0-beta5+` (Python 3.12, GTK4 / libadwaita, bundled `aiohttp`)
- **Mobile Target:** iPhone 15 Pro Max (iOS Safari / Home Screen PWA — `430 × 932 pt`, Dynamic Island & home-indicator safe areas), plus tablets and desktop browsers
- **Machine:** Snapmaker Artisan (40W & 10W Diode Lasers) via OctoPrint

See [DESIGN.md](DESIGN.md) for Rayforge addon API details, hooks, and thread-safety notes.
