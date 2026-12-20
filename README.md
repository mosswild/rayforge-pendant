<p align="center">
  <img src="web/public/icon-192.png" alt="Rayforge Pendant Logo" width="112" height="112" />
</p>

<h1 align="center">Rayforge Pendant</h1>

<p align="center">
  A Rayforge addon that serves a customizable, mobile-friendly Wi-Fi web pendant for laser macros, jogging, framing, and job control.
</p>

---

## Screenshots

| Main Pendant View | Live Enclosure Webcam |
| :---: | :---: |
| <img src="docs/screenshots/pendant_main.png" alt="Main Pendant View" width="300" /> | <img src="docs/screenshots/pendant_webcam.png" alt="Live Enclosure Webcam View" width="300" /> |

| Collapsed Jog (DRO Bar) | Edit Mode & Tile Inspector |
| :---: | :---: |
| <img src="docs/screenshots/pendant_collapsed.png" alt="Collapsed Jog View" width="300" /> | <img src="docs/screenshots/pendant_edit_mode.png" alt="Edit Mode and Tile Inspector" width="300" /> |

## Why a Rayforge Addon?
Rayforge's built-in **Machine → Macros** submenu buries frequently used laser workflow commands (`Crosshair On/Off`, `Zero Origin at Crosshair`, `Enclosure Fan On/Off`, `Park Head`, `Return to Origin`) several clicks deep. Serving the pendant directly from a **Rayforge (`1.15.0-beta5+`) addon** lets you open it on your phone, tablet, or any browser on your local Wi-Fi—no dedicated hardware or native app install required—while keeping Rayforge as the **single source of truth**:
- Reads macros, camera config, and live status directly from the active Rayforge machine profile (`machine.macros`, `machine.cameras`).
- Triggers native Rayforge actions (**Pointer Alignment**, **Frame**, **Frame Outline**, **Home**, **Send Job**, **Pause/Resume**, **Jog**, **STOP JOB**) safely on the GTK main loop (`GLib.idle_add`).
- Uses Rayforge's bundled `aiohttp` with **zero extra Python dependencies**.

## Features
- **Compact Circular Jog Panel:** Segmented CNC-style XY ring, vertical `Z+ / Z−` pill rocker, and `0.1`, `1`, `10`, `100 mm` tap-only step pills (prevents runaway buffered moves over Wi-Fi), collapsible into a slim `X · Y · Z` DRO bar.
- **Unified 4-Column Tile Grid:** Single macros, composite **ON/OFF toggle macros** (auto-paired on first run for matching `On`/`Off` macros), and built-in Rayforge actions all live together on the same grid.
- **Live Edit Mode:** Drag-to-reorder, draggable corner resize grips (up to `4×4`), add/remove tiles, and a bottom inspector sheet for icons, accent colors, label visibility, and separate (or synced) **ON / OFF** visual states—persisted per machine and live-synced across devices over WebSockets.
- **Workshop Safety:** **1.2s press-and-hold** guard on `Send Job`, and a sticky bottom **STOP JOB** bar (muted while idle, bright red while running/held, always instant single-tap).
- **Webcam Preview & Optional PIN:** Auto-detects HTTP/HTTPS cameras configured on your Rayforge machine (or override in **Preferences → Web Pendant** with an inline **Preview** test button) and optionally gates LAN access with a PIN embedded in the QR code.
- **QR Code Quick-Connect:** Open **Tools → Web Pendant & QR Code...** in Rayforge to scan the URL directly from your phone camera and **Add to Home Screen** as a full-screen PWA.

## Quick Start

### 1. Install into Rayforge (macOS)
```bash
git clone git@github.com:mosswild/rayforge-pendant.git
cd rayforge-pendant
./scripts/install-dev.sh
```
This builds the React + TypeScript + Vite bundle into `rayforge_pendant/static/` (also prebuilt in the repo) and symlinks the addon into `~/Library/Application Support/rayforge/addons/rayforge-pendant`. Restart Rayforge and open **Tools → Web Pendant & QR Code...**.

### 2. Develop & Test Without Rayforge (Standalone Mock Mode)
```bash
# Mock backend preloaded with Snapmaker Artisan macros
python3 -m rayforge_pendant.mock_server --port 8765

# Optional: Vite HMR dev server proxied to :8765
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
