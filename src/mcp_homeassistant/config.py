"""Configuration handling for mcp_homeassistant."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

from dotenv import load_dotenv

# Load .env file if present in cwd or standard locations
load_dotenv()


def _bool_from_env(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Config:
    """Home Assistant MCP configuration settings."""

    # HTTP/HTTPS REST API settings
    url: str
    token: str
    verify_ssl: bool
    timeout: float

    # SSH settings
    ssh_enabled: bool
    ssh_host: str
    ssh_port: int
    ssh_user: str
    ssh_key_path: Optional[str]
    ssh_key_passphrase: Optional[str]
    ssh_password: Optional[str]
    ssh_timeout: float
    config_dir: str

    # Safety
    readonly: bool

    @classmethod
    def from_env(cls) -> Config:
        """Construct configuration from environment variables."""
        raw_url = os.getenv("HASS_URL", "").strip().rstrip("/")
        if not raw_url:
            raw_url = "http://homeassistant.local:8123"

        parsed = urlparse(raw_url)
        default_host = parsed.hostname or "homeassistant.local"

        ssh_host = os.getenv("HASS_SSH_HOST", "").strip() or default_host
        ssh_port_str = os.getenv("HASS_SSH_PORT", "22").strip()
        try:
            ssh_port = int(ssh_port_str)
        except ValueError:
            ssh_port = 22

        timeout_str = os.getenv("HASS_TIMEOUT", "30").strip()
        try:
            timeout = float(timeout_str)
        except ValueError:
            timeout = 30.0

        ssh_timeout_str = os.getenv("HASS_SSH_TIMEOUT", "30").strip()
        try:
            ssh_timeout = float(ssh_timeout_str)
        except ValueError:
            ssh_timeout = 30.0

        key_path = os.getenv("HASS_SSH_KEY_PATH")
        if key_path:
            key_path = os.path.expanduser(key_path.strip())

        config_dir = os.getenv("HASS_CONFIG_DIR", "/config").strip() or "/config"

        return cls(
            url=raw_url,
            token=os.getenv("HASS_TOKEN", "").strip(),
            verify_ssl=_bool_from_env("HASS_VERIFY_SSL", default=True),
            timeout=timeout,
            ssh_enabled=_bool_from_env("HASS_SSH_ENABLED", default=True),
            ssh_host=ssh_host,
            ssh_port=ssh_port,
            ssh_user=os.getenv("HASS_SSH_USER", "root").strip(),
            ssh_key_path=key_path,
            ssh_key_passphrase=os.getenv("HASS_SSH_KEY_PASSPHRASE"),
            ssh_password=os.getenv("HASS_SSH_PASSWORD"),
            ssh_timeout=ssh_timeout,
            config_dir=config_dir,
            readonly=_bool_from_env("HASS_READONLY", default=False),
        )

    @property
    def is_api_configured(self) -> bool:
        """Check if minimum REST API configuration is present."""
        return bool(self.url and self.token)

    @property
    def is_ssh_configured(self) -> bool:
        """Check if SSH credentials and host are configured."""
        if not self.ssh_enabled:
            return False
        return bool(self.ssh_host and (self.ssh_key_path or self.ssh_password))


_config: Optional[Config] = None


def get_config() -> Config:
    """Get or initialize singleton Config."""
    global _config
    if _config is None:
        _config = Config.from_env()
    return _config


def set_config(config: Config) -> None:
    """Override singleton configuration (e.g. for testing)."""
    global _config
    _config = config
