"""Unit tests for configuration loading."""

import os
from unittest.mock import patch

from mcp_homeassistant.config import Config, get_config, set_config


def test_config_defaults():
    with patch.dict(os.environ, {}, clear=True):
        cfg = Config.from_env()
        assert cfg.url == "http://homeassistant.local:8123"
        assert cfg.token == ""
        assert cfg.verify_ssl is True
        assert cfg.timeout == 30.0
        assert cfg.ssh_enabled is True
        assert cfg.ssh_host == "homeassistant.local"
        assert cfg.ssh_port == 22
        assert cfg.ssh_user == "root"
        assert cfg.config_dir == "/config"
        assert cfg.readonly is False
        assert cfg.is_api_configured is False
        assert cfg.is_ssh_configured is False


def test_config_custom_values():
    env = {
        "HASS_URL": "https://my-ha.internal:8443/",
        "HASS_TOKEN": "my-secret-token",
        "HASS_VERIFY_SSL": "false",
        "HASS_TIMEOUT": "15",
        "HASS_SSH_ENABLED": "true",
        "HASS_SSH_HOST": "192.168.1.100",
        "HASS_SSH_PORT": "22222",
        "HASS_SSH_USER": "admin",
        "HASS_SSH_PASSWORD": "mypassword",
        "HASS_CONFIG_DIR": "/home/homeassistant/.homeassistant",
        "HASS_READONLY": "true",
    }
    with patch.dict(os.environ, env, clear=True):
        cfg = Config.from_env()
        assert cfg.url == "https://my-ha.internal:8443"
        assert cfg.token == "my-secret-token"
        assert cfg.verify_ssl is False
        assert cfg.timeout == 15.0
        assert cfg.ssh_enabled is True
        assert cfg.ssh_host == "192.168.1.100"
        assert cfg.ssh_port == 22222
        assert cfg.ssh_user == "admin"
        assert cfg.ssh_password == "mypassword"
        assert cfg.config_dir == "/home/homeassistant/.homeassistant"
        assert cfg.readonly is True
        assert cfg.is_api_configured is True
        assert cfg.is_ssh_configured is True


def test_get_and_set_config():
    custom = Config(
        url="http://test.local",
        token="test-token",
        verify_ssl=True,
        timeout=10.0,
        ssh_enabled=False,
        ssh_host="test.local",
        ssh_port=22,
        ssh_user="root",
        ssh_key_path=None,
        ssh_key_passphrase=None,
        ssh_password=None,
        ssh_timeout=10.0,
        config_dir="/config",
        readonly=False,
    )
    set_config(custom)
    assert get_config() is custom
