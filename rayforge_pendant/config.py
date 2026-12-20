"""Configuration and data directory management for Rayforge Web Pendant."""

from __future__ import annotations

import json
import logging
import os
import platform
import socket
from dataclasses import asdict, dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8765


def get_data_dir(override: Path | None = None) -> Path:
    """Return the persistent data directory for addon settings and layouts."""
    if override is not None:
        override.mkdir(parents=True, exist_ok=True)
        return override

    env_dir = os.environ.get("RAYFORGE_PENDANT_DATA_DIR")
    if env_dir:
        path = Path(env_dir).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path

    system = platform.system()
    if system == "Darwin":
        base = Path.home() / "Library" / "Application Support" / "rayforge"
    elif system == "Windows":
        appdata = os.environ.get("APPDATA", str(Path.home()))
        base = Path(appdata) / "rayforge"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
        base = Path(xdg) / "rayforge"

    data_dir = base / "addons_data" / "rayforge_pendant"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


@dataclass
class PendantSettings:
    """Persisted user settings for the Web Pendant server."""

    enabled: bool = True
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    pin: str = ""
    webcam_url: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> PendantSettings:
        port = data.get("port", DEFAULT_PORT)
        try:
            port = int(port)
            if not 1 <= port <= 65535:
                port = DEFAULT_PORT
        except (TypeError, ValueError):
            port = DEFAULT_PORT

        return cls(
            enabled=bool(data.get("enabled", True)),
            host=str(data.get("host", DEFAULT_HOST) or DEFAULT_HOST),
            port=port,
            pin=str(data.get("pin", "") or "").strip(),
            webcam_url=str(data.get("webcam_url", "") or "").strip(),
        )

    def to_dict(self) -> dict:
        return asdict(self)


class SettingsStore:
    """Loads and saves PendantSettings as JSON."""

    def __init__(self, data_dir: Path | None = None):
        self.data_dir = get_data_dir(data_dir)
        self.path = self.data_dir / "settings.json"

    def load(self) -> PendantSettings:
        if not self.path.exists():
            return PendantSettings()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return PendantSettings.from_dict(raw)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to load pendant settings from %s: %s", self.path, exc)
        return PendantSettings()

    def save(self, settings: PendantSettings) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(settings.to_dict(), indent=2), encoding="utf-8")
        tmp.replace(self.path)


def get_lan_ip() -> str:
    """Best-effort LAN IPv4 address for connecting from a phone."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        sock.close()
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return "127.0.0.1"


def get_mdns_hostname() -> str:
    """Return mDNS .local hostname on macOS/Linux when available."""
    host = socket.gethostname().strip()
    if not host:
        return get_lan_ip()
    if host.endswith(".local"):
        return host
    if "." not in host and platform.system() == "Darwin":
        return f"{host}.local"
    return host


def build_pendant_urls(port: int, pin: str = "") -> tuple[str, str]:
    """Return (primary_url, ip_fallback_url) with optional token query param."""
    suffix = f"/?token={pin}" if pin else "/"
    mdns = get_mdns_hostname()
    lan_ip = get_lan_ip()
    primary = f"http://{mdns}:{port}{suffix}"
    ip_url = f"http://{lan_ip}:{port}{suffix}"
    return primary, ip_url
