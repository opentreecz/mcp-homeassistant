"""Unit tests for Home Assistant REST API client."""

from unittest.mock import MagicMock, patch

import pytest

from mcp_homeassistant.api_client import HomeAssistantAPIError, HomeAssistantClient
from mcp_homeassistant.config import Config


@pytest.fixture
def mock_config():
    return Config(
        url="http://mock-ha:8123",
        token="test-token",
        verify_ssl=True,
        timeout=5.0,
        ssh_enabled=True,
        ssh_host="mock-ha",
        ssh_port=22,
        ssh_user="root",
        ssh_key_path=None,
        ssh_key_passphrase=None,
        ssh_password=None,
        ssh_timeout=5.0,
        config_dir="/config",
        readonly=False,
    )


def test_api_client_missing_token():
    cfg = Config(
        url="http://mock-ha:8123",
        token="",
        verify_ssl=True,
        timeout=5.0,
        ssh_enabled=True,
        ssh_host="mock-ha",
        ssh_port=22,
        ssh_user="root",
        ssh_key_path=None,
        ssh_key_passphrase=None,
        ssh_password=None,
        ssh_timeout=5.0,
        config_dir="/config",
        readonly=False,
    )
    client = HomeAssistantClient(cfg)
    with pytest.raises(HomeAssistantAPIError) as exc_info:
        client.check_api()
    assert "HASS_TOKEN is not configured" in str(exc_info.value)


@patch("requests.Session.request")
def test_api_client_check_api(mock_req, mock_config):
    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.json.return_value = {"message": "API running."}
    mock_req.return_value = mock_resp

    client = HomeAssistantClient(mock_config)
    res = client.check_api()
    assert res == {"message": "API running."}
    mock_req.assert_called_once_with(
        method="GET",
        url="http://mock-ha:8123/api/",
        params=None,
        json=None,
        timeout=5.0,
        verify=True,
    )


@patch("requests.Session.request")
def test_api_client_get_states(mock_req, mock_config):
    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.json.return_value = [
        {"entity_id": "light.desk", "state": "on", "attributes": {"brightness": 200}},
        {"entity_id": "sensor.temp", "state": "21.5", "attributes": {"unit_of_measurement": "°C"}},
    ]
    mock_req.return_value = mock_resp

    client = HomeAssistantClient(mock_config)
    states = client.get_states()
    assert len(states) == 2
    assert states[0]["entity_id"] == "light.desk"


@patch("requests.Session.request")
def test_api_client_call_service(mock_req, mock_config):
    mock_resp = MagicMock()
    mock_resp.ok = True
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.json.return_value = [{"entity_id": "light.desk", "state": "on"}]
    mock_req.return_value = mock_resp

    client = HomeAssistantClient(mock_config)
    res = client.call_service(
        "light", "turn_on", service_data={"brightness": 255}, target={"entity_id": "light.desk"}
    )
    assert len(res) == 1
    mock_req.assert_called_once_with(
        method="POST",
        url="http://mock-ha:8123/api/services/light/turn_on",
        params=None,
        json={"brightness": 255, "target": {"entity_id": "light.desk"}},
        timeout=5.0,
        verify=True,
    )


def test_api_client_readonly_blocks_mutations(mock_config):
    mock_config.readonly = True
    client = HomeAssistantClient(mock_config)
    with pytest.raises(HomeAssistantAPIError) as exc:
        client.set_state("light.desk", "on")
    assert "read-only mode" in str(exc.value)

    with pytest.raises(HomeAssistantAPIError) as exc:
        client.call_service("light", "turn_on")
    assert "read-only mode" in str(exc.value)


@patch("requests.Session.request")
def test_api_client_http_error(mock_req, mock_config):
    mock_resp = MagicMock()
    mock_resp.ok = False
    mock_resp.status_code = 401
    mock_resp.json.return_value = {"message": "Invalid token"}
    mock_resp.text = '{"message": "Invalid token"}'
    mock_req.return_value = mock_resp

    client = HomeAssistantClient(mock_config)
    with pytest.raises(HomeAssistantAPIError) as exc_info:
        client.get_config()
    assert exc_info.value.status_code == 401
    assert "Invalid token" in str(exc_info.value)
