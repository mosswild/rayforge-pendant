<p align="center">
  <img src="web/public/icon-192.png" alt="Rayforge Pendant Logo" width="112" height="112" />
</p>

<h1 align="center">Rayforge Pendant</h1>

<p align="center">
  A Rayforge addon that serves a customizable, mobile-friendly Wi-Fi web pendant for laser macros, jogging, framing, and job control.
</p>

<p align="center">
  <img src="docs/screenshots/pendant_main.png" alt="Rayforge Pendant Main View" width="320" />
</p>

---

## Why a Rayforge Addon?
Rayforge's built-in **Machine → Macros** submenu buries frequently used laser workflow commands (`Crosshair On/Off`, `Zero Origin at Crosshair`, `Enclosure Fan On/Off`, `Park Head`, `Return to Origin`) several clicks deep. Serving the pendant directly from a **Rayforge (`1.15.0-beta5+`) addon** lets you open it on your phone, tablet, or any browser on your local Wi-Fi—no dedicated hardware or native app install required—while keeping Rayforge as the **single source of truth**:

- Reads macros, camera config, and live status directly from the active Rayforge machine profile (`machine.macros`, `machine.cameras`).
- Triggers native Rayforge actions (**Pointer Alignment**, **Frame**, **Frame Outline**, **Home**, **Send Job**, **Pause/Resume**, **Jog**, **STOP JOB**) safely on the GTK main loop (`GLib.idle_add`).
- Uses Rayforge's bundled `aiohttp` with **zero extra Python dependencies**.

---

## Live Enclosure Webcam & Workshop Safety

<table>
  <tr>
    <td valign="top">
      <ul>
        <li><strong>Auto-detected camera feed:</strong> Automatically picks up HTTP/HTTPS cameras configured on your Rayforge machine (or override in <strong>Preferences → Web Pendant</strong> with an inline <strong>Preview</strong> test button).</li>
        <li><strong>Flicker-free mobile streaming:</strong> Proxied through the addon with snapshot frame preloading so it works smoothly on iOS Safari without CORS issues.</li>
        <li><strong>1.2s Hold-to-Send guard:</strong> <code>Send Job</code> requires a 1.2-second press-and-hold so an accidental tap can never fire the laser.</li>
        <li><strong>Instant STOP JOB bar:</strong> Muted while idle, bright red during <code>RUN</code> / <code>HOLD</code>, and always single-tap immediate cancel.</li>
        <li><strong>Optional LAN PIN:</strong> Gate local network access in Preferences—the Rayforge QR code embeds the token for one-scan phone sign-in.</li>
      </ul>
    </td>
    <td width="300" align="center">
      <img src="docs/screenshots/pendant_webcam.png" alt="Live Enclosure Webcam View" width="270" />
    </td>
  </tr>
</table>

---

## Compact Jogging & Collapsible DRO Bar

<table>
  <tr>
    <td width="300" align="center">
      <img src="docs/screenshots/pendant_collapsed.png" alt="Collapsed Jog DRO Bar" width="270" />
    </td>
    <td valign="top">
      <ul>
        <li><strong>Circular CNC-style XY ring:</strong> Precision quarter-wedge touch targets with a recessed <code>XY</code> hub and sky-blue tap feedback.</li>
        <li><strong>Vertical Z rocker &amp; step pills:</strong> Smooth <code>Z+ / Z−</code> pill rocker paired with tap-only <code>0.1</code>, <code>1</code>, <code>10</code>, and <code>100 mm</code> increments (prevents runaway buffered moves over Wi-Fi).</li>
        <li><strong>Collapsible to a slim DRO bar:</strong> Tap <strong>Hide</strong> to fold the jog pad away and keep a live <code>X · Y · Z</code> readout while maximizing room for macro tiles.</li>
      </ul>
    </td>
  </tr>
</table>

---

## Customizable Tile Grid & Live Edit Mode

<table>
  <tr>
    <td valign="top">
      <ul>
        <li><strong>Unified 4-column grid:</strong> Single Rayforge macros, composite <strong>ON/OFF toggle macros</strong> (auto-paired on first run for matching <code>On</code>/<code>Off</code> macros), and built-in Rayforge actions all live together.</li>
        <li><strong>Drag &amp; corner-grip resize:</strong> Reorder tiles by dragging and resize directly via each tile's corner grip up to <code>4×4</code>.</li>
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

### 1. Install into Rayforge (macOS)
```bash
git clone git@github.com:mosswild/rayforge-pendant.git
cd rayforge-pendant
./scripts/install-dev.sh
```
This builds the React + TypeScript + Vite bundle into `rayforge_pendant/static/` (also prebuilt in the repo) and symlinks the addon into `~/Library/Application Support/rayforge/addons/rayforge-pendant`. Restart Rayforge and open **Tools → Web Pendant & QR Code...** to scan the QR code from your phone (in iOS Safari, tap **Share → Add to Home Screen** for full-screen PWA mode).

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
