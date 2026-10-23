"""Unit tests for SSH client."""

from unittest.mock import MagicMock, patch

import pytest

from mcp_homeassistant.config import Config
from mcp_homeassistant.ssh_client import HomeAssistantSSHClient, SSHClientError


@pytest.fixture
def mock_ssh_config():
    return Config(
        url="http://mock-ha:8123",
        token="test-token",
        verify_ssl=True,
        timeout=5.0,
        ssh_enabled=True,
        ssh_host="192.168.1.50",
        ssh_port=22,
        ssh_user="root",
        ssh_key_path="/dummy/key",
        ssh_key_passphrase=None,
        ssh_password=None,
        ssh_timeout=5.0,
        config_dir="/config",
        readonly=False,
    )


def test_ssh_resolve_path(mock_ssh_config):
    client = HomeAssistantSSHClient(mock_ssh_config)
    assert client.resolve_path("configuration.yaml") == "/config/configuration.yaml"
    assert (
        client.resolve_path("blueprints/automation/test.yaml")
        == "/config/blueprints/automation/test.yaml"
    )
    assert client.resolve_path("/etc/hosts") == "/etc/hosts"


def test_ssh_disabled(mock_ssh_config):
    mock_ssh_config.ssh_enabled = False
    client = HomeAssistantSSHClient(mock_ssh_config)
    with pytest.raises(SSHClientError) as exc:
        client.run_command("uptime")
    assert "disabled" in str(exc.value)


def test_ssh_readonly_blocks_dangerous_commands(mock_ssh_config):
    mock_ssh_config.readonly = True
    client = HomeAssistantSSHClient(mock_ssh_config)
    with pytest.raises(SSHClientError) as exc:
        client.run_command("rm -rf /config/automations.yaml")
    assert "read-only mode" in str(exc.value)

    with pytest.raises(SSHClientError) as exc:
        client.run_command("ha core restart")
    assert "read-only mode" in str(exc.value)

    with pytest.raises(SSHClientError) as exc:
        client.write_file("configuration.yaml", "test: 123")
    assert "read-only mode" in str(exc.value)


@patch("paramiko.SSHClient")
def test_ssh_run_command_success(mock_paramiko_cls, mock_ssh_config):
    mock_ssh = MagicMock()
    mock_paramiko_cls.return_value = mock_ssh

    mock_channel = MagicMock()
    mock_channel.recv_exit_status.return_value = 0
    mock_stdout = MagicMock()
    mock_stdout.channel = mock_channel
    mock_stdout.read.return_value = b"Linux homeassistant 6.6.0\n"

    mock_stderr = MagicMock()
    mock_stderr.read.return_value = b""

    mock_ssh.exec_command.return_value = (MagicMock(), mock_stdout, mock_stderr)

    with patch("os.path.isfile", return_value=True):
        client = HomeAssistantSSHClient(mock_ssh_config)
        code, out, err = client.run_command("uname -a")
        assert code == 0
        assert "Linux homeassistant" in out
        assert err == ""
