"""GTK4 / libadwaita QR code dialog and Rayforge Preferences page."""

from __future__ import annotations

import logging
import threading
import urllib.request
import webbrowser
from typing import Any, Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GLib, Gtk

from rayforge.ui_gtk.shared.preferences_page import TrackedPreferencesPage

from .config import PendantSettings, SettingsStore, build_pendant_urls
from .qr import encode_qr_matrix

logger = logging.getLogger(__name__)


class QrDrawingArea(Gtk.DrawingArea):
    """Renders a crisp scannable QR code using Cairo."""

    def __init__(self, payload: str, pixel_size: int = 240):
        super().__init__()
        self._matrix: list[list[bool]] = []
        self.set_content_width(pixel_size)
        self.set_content_height(pixel_size)
        self.set_halign(Gtk.Align.CENTER)
        self.set_draw_func(self._on_draw)
        self.set_payload(payload)

    def set_payload(self, payload: str) -> None:
        try:
            self._matrix = encode_qr_matrix(payload)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to encode QR payload: %s", exc)
            self._matrix = []
        self.queue_draw()

    def _on_draw(self, _area: Gtk.DrawingArea, cr: Any, width: int, height: int) -> None:
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        if not self._matrix:
            return

        quiet = 4
        n = len(self._matrix)
        total = n + quiet * 2
        cell = min(width, height) / total
        ox = (width - cell * total) / 2.0
        oy = (height - cell * total) / 2.0

        cr.set_source_rgb(0.0, 0.0, 0.0)
        for r, row in enumerate(self._matrix):
            for c, dark in enumerate(row):
                if dark:
                    cr.rectangle(
                        ox + (c + quiet) * cell,
                        oy + (r + quiet) * cell,
                        cell + 0.35,
                        cell + 0.35,
                    )
        cr.fill()


class PendantQrDialog(Adw.Window):
    """Dialog showing the Web Pendant LAN URLs and a scannable QR code."""

    def __init__(
        self,
        parent: Gtk.Window | None,
        settings: PendantSettings,
        is_running: bool,
    ):
        super().__init__(
            title="Web Pendant",
            transient_for=parent,
            modal=True,
            default_width=380,
            default_height=480,
            resizable=False,
        )
        primary_url, ip_url = build_pendant_urls(settings.port, settings.pin)

        toolbar_view = Adw.ToolbarView()
        toolbar_view.add_top_bar(Adw.HeaderBar())

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=14,
            margin_top=16,
            margin_bottom=20,
            margin_start=20,
            margin_end=20,
        )

        status_text = (
            f"Server running on port {settings.port}"
            if is_running
            else "Server is stopped (enable in Preferences → Web Pendant)"
        )
        status_label = Gtk.Label(label=status_text)
        status_label.add_css_class("dim-label")
        box.append(status_label)

        qr_frame = Gtk.Frame()
        qr_frame.set_halign(Gtk.Align.CENTER)
        qr_frame.set_child(QrDrawingArea(ip_url if ip_url else primary_url, pixel_size=230))
        box.append(qr_frame)

        hint = Gtk.Label(
            label="Scan with your iPhone or Android camera on the same Wi-Fi network.\n"
            "In Safari, tap Share → Add to Home Screen for full-screen mode.",
            wrap=True,
            justify=Gtk.Justification.CENTER,
        )
        hint.add_css_class("dim-label")
        box.append(hint)

        url_group = Adw.PreferencesGroup()
        primary_row = Adw.ActionRow(title="Local URL", subtitle=primary_url)
        url_group.add(primary_row)
        if ip_url != primary_url:
            ip_row = Adw.ActionRow(title="IP Fallback", subtitle=ip_url)
            url_group.add(ip_row)
        box.append(url_group)

        btn_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10,
            halign=Gtk.Align.CENTER,
        )

        copy_btn = Gtk.Button(label="Copy URL")
        copy_btn.connect("clicked", lambda _b: self._copy_url(primary_url))
        btn_row.append(copy_btn)

        open_btn = Gtk.Button(label="Open in Browser")
        open_btn.add_css_class("suggested-action")
        open_btn.set_sensitive(is_running)
        open_btn.connect("clicked", lambda _b: webbrowser.open(f"http://127.0.0.1:{settings.port}/" + (f"?token={settings.pin}" if settings.pin else "")))
        btn_row.append(open_btn)

        box.append(btn_row)
        toolbar_view.set_content(box)
        self.set_content(toolbar_view)

    def _copy_url(self, url: str) -> None:
        display = Gdk.Display.get_default()
        if display is not None:
            display.get_clipboard().set(url)


def _fetch_webcam_frame(url: str, timeout: float = 4.0) -> bytes:
    """Fetch a single JPEG/PNG frame from a snapshot or MJPEG stream URL."""
    req = urllib.request.Request(url, headers={"User-Agent": "RayforgePendant/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "multipart" not in ctype:
            return resp.read(5 * 1024 * 1024)
        # Read chunks until we capture one full JPEG frame (FFD8 ... FFD9).
        buf = bytearray()
        while len(buf) < 2 * 1024 * 1024:
            chunk = resp.read(16384)
            if not chunk:
                break
            buf.extend(chunk)
            start = buf.find(b"\xff\xd8")
            if start != -1:
                end = buf.find(b"\xff\xd9", start + 2)
                if end != -1:
                    return bytes(buf[start : end + 2])
        raise RuntimeError("Could not extract a JPEG frame from MJPEG stream")


class PendantSettingsPage(TrackedPreferencesPage):
    """Rayforge Preferences page for configuring the Web Pendant server."""

    key = "rayforge_pendant"
    path_prefix = "/pendant"

    def __init__(
        self,
        settings_store: SettingsStore | None = None,
        on_settings_changed: Callable[[PendantSettings], None] | None = None,
        get_detected_webcam_url: Callable[[], str] | None = None,
        **kwargs: Any,
    ):
        super().__init__(
            title="Web Pendant",
            icon_name="network-server-symbolic",
            **kwargs,
        )
        self._store = settings_store or SettingsStore()
        self._on_changed = on_settings_changed
        self._get_detected_webcam_url = get_detected_webcam_url
        self._settings = self._store.load()

        server_group = Adw.PreferencesGroup(
            title="Local Wi-Fi Web Pendant",
            description="Access Rayforge macros, jogging, and framing from your phone or browser.",
        )

        self._enabled_row = Adw.SwitchRow(
            title="Enable Web Pendant Server",
            subtitle="Serve the touch pendant on your local network",
        )
        self._enabled_row.set_active(self._settings.enabled)
        self._enabled_row.connect("notify::active", self._on_ui_change)
        server_group.add(self._enabled_row)

        self._port_row = Adw.SpinRow.new_with_range(1024, 65535, 1)
        self._port_row.set_title("Port")
        self._port_row.set_subtitle("Default: 8765")
        self._port_row.set_value(self._settings.port)
        self._port_row.connect("notify::value", self._on_ui_change)
        server_group.add(self._port_row)

        self._pin_row = Adw.PasswordEntryRow(title="Optional Access PIN / Token")
        self._pin_row.set_text(self._settings.pin)
        self._pin_row.connect("changed", self._on_ui_change)
        server_group.add(self._pin_row)

        self.add(server_group)

        detected = self._detected_url()
        cam_desc = (
            f"Leave blank to auto-use Rayforge's machine camera ({detected})."
            if detected
            else "Optional OctoPrint snapshot or MJPEG stream URL (proxied through the addon)."
        )
        cam_group = Adw.PreferencesGroup(
            title="Webcam Preview",
            description=cam_desc,
        )
        self._webcam_row = Adw.EntryRow(title="Webcam URL Override")
        self._webcam_row.set_text(self._settings.webcam_url)
        self._webcam_row.connect("changed", self._on_ui_change)
        cam_group.add(self._webcam_row)

        preview_row = Adw.ActionRow(
            title="Test Camera Connection",
            subtitle=self._effective_url() or "Enter a URL above or configure a camera on your machine",
        )
        self._preview_row = preview_row
        self._preview_btn = Gtk.Button(label="Preview")
        self._preview_btn.set_valign(Gtk.Align.CENTER)
        self._preview_btn.connect("clicked", self._on_preview_clicked)
        preview_row.add_suffix(self._preview_btn)
        cam_group.add(preview_row)

        self._preview_picture = Gtk.Picture()
        self._preview_picture.set_size_request(-1, 200)
        self._preview_picture.set_can_shrink(True)
        self._preview_picture.set_visible(False)
        self._preview_picture.set_margin_top(8)
        cam_group.add(self._preview_picture)

        self.add(cam_group)

    def _detected_url(self) -> str:
        if self._get_detected_webcam_url is None:
            return ""
        try:
            return self._get_detected_webcam_url() or ""
        except Exception:  # noqa: BLE001
            return ""

    def _effective_url(self) -> str:
        return self._webcam_row.get_text().strip() or self._detected_url()

    def _on_preview_clicked(self, _btn: Gtk.Button) -> None:
        url = self._effective_url()
        if not url:
            self._preview_row.set_subtitle("No webcam URL configured or detected")
            self._preview_picture.set_visible(False)
            return

        self._preview_btn.set_sensitive(False)
        self._preview_row.set_subtitle(f"Connecting to {url}...")

        def _worker() -> None:
            try:
                data = _fetch_webcam_frame(url)
                GLib.idle_add(self._on_preview_success, url, data)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._on_preview_error, str(exc))

        threading.Thread(target=_worker, name="pendant-cam-preview", daemon=True).start()

    def _on_preview_success(self, url: str, data: bytes) -> bool:
        self._preview_btn.set_sensitive(True)
        try:
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
            self._preview_picture.set_paintable(texture)
            self._preview_picture.set_visible(True)
            self._preview_row.set_subtitle(f"Connected ({url})")
        except Exception as exc:  # noqa: BLE001
            self._preview_picture.set_visible(False)
            self._preview_row.set_subtitle(f"Invalid image data: {exc}")
        return GLib.SOURCE_REMOVE

    def _on_preview_error(self, message: str) -> bool:
        self._preview_btn.set_sensitive(True)
        self._preview_picture.set_visible(False)
        self._preview_row.set_subtitle(f"Failed: {message}")
        return GLib.SOURCE_REMOVE

    def _on_ui_change(self, *_args: Any) -> None:
        updated = PendantSettings(
            enabled=bool(self._enabled_row.get_active()),
            host=self._settings.host,
            port=int(self._port_row.get_value()),
            pin=self._pin_row.get_text().strip(),
            webcam_url=self._webcam_row.get_text().strip(),
        )
        self._settings = updated
        self._store.save(updated)
        self._preview_row.set_subtitle(
            self._effective_url() or "Enter a URL above or configure a camera on your machine"
        )
        if self._on_changed is not None:
            self._on_changed(updated)
