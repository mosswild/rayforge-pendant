<p align="center">
  <img src="web/public/icon-192.png" alt="Rayforge Pendant Logo" width="112" height="112" />
</p>

<h1 align="center">Rayforge Pendant</h1>

<p align="center">
  A Rayforge addon that serves a customizable, mobile-friendly Wi-Fi web pendant for laser macros, jogging, framing, and job control.
</p>

<p align="center">
  <em>In CNC and laser fabrication, a <strong>pendant</strong> is a handheld remote controller you use while standing right at the machine to jog axes, align workpieces, set origin, and stop jobs without walking back to the computer. <strong>Rayforge Pendant</strong> turns your phone, tablet, or any browser on your local Wi-Fi into one—no dedicated hardware required.</em>
</p>

<p align="center">
  <img src="docs/screenshots/pendant_main.png" alt="Rayforge Pendant Main View" width="320" />
</p>

---

## Why a Rayforge Addon?
Rayforge's built-in **Machine → Macros** submenu buries frequently used laser workflow commands (`Crosshair On/Off`, `Zero Origin at Crosshair`, `Enclosure Fan On/Off`, `Park Head`, `Return to Origin`) several clicks deep. Serving the pendant directly from a **Rayforge (`1.15.0-beta5+`) addon** lets you open it on your phone, tablet, or any browser on your local Wi-Fi—no dedicated hardware or native app install required—while keeping Rayforge as the **single source of truth**:

- Reads macros, camera config, and live status directly from the active Rayforge machine profile (`machine.macros`, `machine.cameras`).
- Triggers native Rayforge actions (**Pointer Alignment**, **Focus Laser**, **Frame**, **Frame Outline**, **Pointer Dry Run**, **Home**, **Move/Zero Origin**, **Clear Alarm**, **Reconnect**, **Send Job**, **Send Command (G-code)**, **Pause/Resume**, **Jog**, **STOP JOB**) safely on the GTK main loop (`GLib.idle_add`).
- **Compact circular jog pad:** Precision quarter-wedge XY ring, vertical `Z+ / Z−` pill rocker, and tap-only `0.1 / 1 / 10 / 100 mm` steps that collapse into a slim `X · Y · Z` DRO bar.
- Uses Rayforge's bundled `aiohttp` with **zero extra Python dependencies**.

---

## Live Job Preview & Progress Tracking

<table>
  <tr>
    <td width="300" align="center">
      <img src="docs/screenshots/pendant_job_preview_progress.png" alt="Zoomable Job Preview and Live Progress Bar" width="270" />
    </td>
    <td valign="top">
      <ul>
        <li><strong>Zoomable Job Preview:</strong> Toggle a live snapshot of Rayforge's machine bed canvas with pinch-to-zoom, scroll-wheel zoom, drag-to-pan, double-tap zoom, and <code>− / 100% / +</code> buttons (mutually exclusive with the webcam panel).</li>
        <li><strong>Live Job Progress Bar:</strong> Automatically appears during <code>RUN</code> / <code>HOLD</code> showing live <code>%</code> complete, elapsed time, and ETA (reads Rayforge's <code>JobMonitor</code> for direct drivers and falls back to OctoPrint's <code>/api/job</code>).</li>
        <li><strong>Safe running state:</strong> Jogging and macro tiles automatically disable while a job is running, while the bottom <strong>STOP JOB</strong> bar lights up bright red for instant single-tap cancel.</li>
      </ul>
    </td>
  </tr>
</table>

---

## Live Enclosure Webcam & Workshop Safety

<table>
  <tr>
    <td valign="top">
      <ul>
        <li><strong>Auto-detected webcam feed:</strong> Picks up HTTP/HTTPS cameras configured on your Rayforge machine (or override in <strong>Preferences → Web Pendant</strong> with an inline <strong>Preview</strong> test button) with flicker-free mobile frame preloading.</li>
        <li><strong>Two-step Send Job confirmation:</strong> Tapping <code>Send Job</code> opens a safety confirmation dialog (with <strong>Cancel</strong> focused by default) so an accidental bump can never fire the laser.</li>
        <li><strong>Optional LAN PIN:</strong> Gate local network access in Preferences—the Rayforge QR code embeds the token for one-scan phone sign-in.</li>
      </ul>
    </td>
    <td width="300" align="center">
      <img src="docs/screenshots/pendant_webcam.png" alt="Live Enclosure Webcam View" width="270" />
    </td>
  </tr>
</table>

---

## Rayforge Integration: QR Quick-Connect & Preferences

<table>
  <tr>
    <td width="270" align="center">
      <img src="docs/screenshots/rayforge_qr_dialog.png" alt="Rayforge Web Pendant QR Dialog" width="245" />
    </td>
    <td valign="top">
      <ul>
        <li><strong>One-scan QR connect:</strong> Open <strong>Tools → Web Pendant &amp; QR Code...</strong> in Rayforge and point your phone camera at the screen—no typing IP addresses.</li>
        <li><strong>Full-screen iOS &amp; Android PWA:</strong> Tap <strong>Share → Add to Home Screen</strong> in Safari to install it as a chrome-free app with the custom Rayforge Pendant icon.</li>
        <li><strong>Native Rayforge Settings:</strong> Configure enable/disable, port, optional PIN/token, and camera URL override (with a built-in <strong>Preview</strong> test button) right inside <strong>Settings → Web Pendant</strong>.</li>
      </ul>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/rayforge_settings.png" alt="Rayforge Web Pendant Settings Page" width="540" />
</p>

---

## Customizable Tile Grid & Live Edit Mode

<table>
  <tr>
    <td valign="top">
      <ul>
        <li><strong>Unified 4-column grid:</strong> Single Rayforge macros, composite <strong>ON/OFF toggle macros</strong> (auto-paired on first run for matching <code>On</code>/<code>Off</code> macros), and 18 built-in Rayforge actions (including a direct <strong>Send Command</strong> G-code dialog with recent command history) all live together.</li>
        <li><strong>Drag, resize &amp; tap-to-add:</strong> Reorder tiles by dragging, resize directly via each tile's corner grip up to <code>4×4</code>, or tap any empty <code>+</code> slot to preview and add a new tile (with <strong>Add / Cancel</strong> confirmation).</li>
        <li><strong>Per-state customization:</strong> Pick icons, accent colors, label visibility, and separate (or synced) <strong>ON / OFF</strong> visual states in the bottom inspector sheet.</li>
        <li><strong>Live multi-device sync:</strong> Layouts persist per machine and sync in real time across phones, tablets, and desktop browsers over WebSockets.</li>
      </ul>
    </td>
    <td width="300" align="center">
      <img src="docs/screenshots/pendant_edit_mode.png" alt="Edit Mode and Tile Inspector" width="270" />
    </td>
  </tr>
</table>

---

## Quick Start

### 1. Install into Rayforge (macOS & Linux)
```bash
git clone git@github.com:mosswild/rayforge-pendant.git
cd rayforge-pendant
./scripts/install-dev.sh
```
This builds the React + TypeScript + Vite bundle into `rayforge_pendant/static/` (or uses the prebuilt bundle if Node/npm isn't installed) and symlinks the addon into Rayforge's `addons/` directory.

On **Windows**, clone or copy this folder into `%APPDATA%\rayforge\addons\rayforge-pendant`.

Restart Rayforge and open **Tools → Web Pendant & QR Code...** to scan the QR code from your phone (in iOS Safari, tap **Share → Add to Home Screen** for full-screen PWA mode).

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

---

## Limitations & Known Caveats

- **Rayforge API version (`1.15.0-beta5+`, `api_version: 27`):** Built against Rayforge's current 1.15 beta internal hooks (`MachineCmd`, `TrackedPreferencesPage`, `MenuPlacement`). Future Rayforge releases may require minor API updates.
- **Optimistic toggle macro state:** G-code controllers don't report whether arbitrary custom macros (e.g., `Enclosure Fan` or `Crosshair`) are currently ON or OFF, so composite `toggle_macro` tiles track state in memory and can drift if toggled outside the pendant. *(Built-in `Pointer Alignment` is synced directly from Rayforge.)*
- **HTTP/HTTPS webcams only:** The webcam proxy supports OctoPrint, mjpg-streamer, uStreamer, ESP32-CAM, and IP cameras. USB webcams attached directly to the host computer are not streamed yet.
- **Local Wi-Fi HTTP only:** Designed strictly for trusted home/workshop LANs (`0.0.0.0:8765`). Traffic is plain HTTP (even with the optional PIN enabled) and should not be exposed to the public internet. Host firewalls must allow incoming LAN connections to Rayforge on port `8765`.
- **XYZ jogging only:** Rotary (`A`/`B` axis) jog controls are not yet implemented.

## Target Environment
- **Host:** macOS / Linux / Windows running Rayforge `1.15.0-beta5+` (driver-agnostic: GRBL, Smoothieware, Marlin, Ruida, xTool, Epilog, OctoPrint)
- **Mobile Target:** iPhone 15 Pro Max (iOS Safari / Home Screen PWA — `430 × 932 pt`, Dynamic Island & home-indicator safe areas), plus tablets and desktop browsers

See [DESIGN.md](DESIGN.md) for Rayforge addon API details, hooks, and thread-safety notes.
