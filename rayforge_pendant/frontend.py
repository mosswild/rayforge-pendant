# flake8: noqa: E402
"""Frontend entry point for the Rayforge Web Pendant addon.

Mirrors the lifecycle pattern of Rayforge's built-in MCP server addon:
- ``main_window_ready`` captures the active MainWindow
- ``register_activations`` starts the background aiohttp HTTP/WS server
- ``register_unloads`` stops the server and disconnects machine signals
- ``register_actions`` adds a "Web Pendant & QR Code..." menu item
- ``register_settings_pages`` adds a Web Pendant page in Preferences
"""

from __future__ import annotations

import logging
from typing import Any

import gi

gi.require_version("Gtk", "4.0")

from gi.repository import Gio, Gtk

from rayforge.core.addon_mgr.activation import ActivationContext
from rayforge.core.hooks import hookimpl
from rayforge.ui_gtk.action_registry import MenuPlacement

from . import ADDON_NAME
from .bridge import RayforgeMachineBridge
from .config import PendantSettings, SettingsStore, build_pendant_urls
from .dialogs import PendantQrDialog, PendantSettingsPage
from .layout import LayoutStore
from .server import PendantHttpServer

logger = logging.getLogger(__name__)

OPEN_PENDANT_ACTION = "open-web-pendant"

_window: Any | None = None
_bridge: RayforgeMachineBridge | None = None
_server: PendantHttpServer | None = None
_settings_store = SettingsStore()


def _find_window() -> Any | None:
    if _window is not None:
        return _window
    for widget in Gtk.Window.list_toplevels():
        if hasattr(widget, "doc_editor"):
            return widget
    return None


def _start_server(settings: PendantSettings) -> None:
    global _bridge, _server
    if not settings.enabled:
        return
    if _server is not None and _server.is_running:
        return
    window = _find_window()
    if window is None:
        logger.warning("Web Pendant addon has no MainWindow to attach to")
        return

    _bridge = RayforgeMachineBridge(window)
    server = PendantHttpServer(
        bridge=_bridge,
        settings=settings,
        layout_store=LayoutStore(_settings_store.data_dir),
    )
    try:
        server.start()
    except (OSError, RuntimeError) as exc:
        logger.error(
            "Web Pendant server could not listen on %s:%s: %s",
            settings.host,
            settings.port,
            exc,
        )
        _bridge.detach()
        _bridge = None
        return

    _server = server
    primary, ip_url = build_pendant_urls(server.port, settings.pin)
    logger.info("Web Pendant ready at %s (IP fallback: %s)", primary, ip_url)


def _stop_server() -> None:
    global _bridge, _server
    if _server is not None:
        _server.stop()
        _server = None
    if _bridge is not None:
        _bridge.detach()
        _bridge = None


def _apply_settings(new_settings: PendantSettings) -> None:
    """Apply live settings updates from Preferences (restarting if port/enabled changed)."""
    if not new_settings.enabled:
        _stop_server()
        return

    if _server is None or not _server.is_running:
        _start_server(new_settings)
        return

    if _server.port != new_settings.port or _server.host != new_settings.host:
        _stop_server()
        _start_server(new_settings)
    else:
        _server.update_settings(new_settings)


def _activate(context: ActivationContext) -> None:
    _ = context
    settings = _settings_store.load()
    _start_server(settings)


def _deactivate() -> None:
    _stop_server()


def _get_detected_webcam_url() -> str:
    if _bridge is None:
        return ""
    try:
        return str(_bridge._snapshot_on_main().get("detected_webcam_url") or "")
    except Exception:  # noqa: BLE001
        return ""


class _ConfiguredSettingsPage(PendantSettingsPage):
    def __init__(self, **kwargs: Any):
        super().__init__(
            settings_store=_settings_store,
            on_settings_changed=_apply_settings,
            get_detected_webcam_url=_get_detected_webcam_url,
            **kwargs,
        )


@hookimpl
def main_window_ready(main_window: Any) -> None:
    global _window
    _window = main_window


@hookimpl
def register_activations(activation_registry: Any) -> None:
    activation_registry.register(ADDON_NAME, _activate)


@hookimpl
def register_unloads(unload_registry: Any) -> None:
    unload_registry.register(ADDON_NAME, _deactivate)


@hookimpl
def register_actions(action_registry: Any) -> None:
    action = Gio.SimpleAction.new(OPEN_PENDANT_ACTION, None)

    def _on_activate(_action: Any, _param: Any) -> None:
        window = getattr(action_registry, "window", None) or _find_window()
        settings = _settings_store.load()
        dialog = PendantQrDialog(
            parent=window,
            settings=settings,
            is_running=bool(_server and _server.is_running),
        )
        dialog.present()

    action.connect("activate", _on_activate)
    action_registry.register(
        action_name=OPEN_PENDANT_ACTION,
        action=action,
        addon_name=ADDON_NAME,
        label="Web Pendant & QR Code...",
        menu=MenuPlacement(menu_id="tools", priority=80),
    )


@hookimpl
def register_settings_pages(settings_page_registry: Any) -> None:
    settings_page_registry.register(_ConfiguredSettingsPage, addon_name=ADDON_NAME)
