"""Unit tests for Home Assistant MCP tools."""

from unittest.mock import patch

from mcp_homeassistant.config import Config, set_config
from mcp_homeassistant.tools import (
    hass_get_state,
    hass_list_entities,
    hass_read_config_file,
    hass_reload_automations,
    hass_render_template,
    hass_set_state,
    hass_toggle,
    hass_trigger_automation,
    hass_turn_off,
    hass_turn_on,
    hass_write_config_file,
)


def setup_function():
    cfg = Config(
        url="http://mock-ha:8123",
        token="valid-token",
        verify_ssl=True,
        timeout=5.0,
        ssh_enabled=True,
        ssh_host="mock-ha",
        ssh_port=22,
        ssh_user="root",
        ssh_key_path=None,
        ssh_key_passphrase=None,
        ssh_password="password",
        ssh_timeout=5.0,
        config_dir="/config",
        readonly=False,
    )
    set_config(cfg)


@patch("mcp_homeassistant.api_client.HomeAssistantClient.get_states")
def test_hass_list_entities(mock_get_states):
    mock_get_states.return_value = [
        {
            "entity_id": "light.kitchen_ceiling",
            "state": "on",
            "attributes": {"friendly_name": "Kitchen Ceiling"},
        },
        {
            "entity_id": "light.living_room",
            "state": "off",
            "attributes": {"friendly_name": "Living Room Light"},
        },
        {
            "entity_id": "switch.coffee_maker",
            "state": "off",
            "attributes": {"friendly_name": "Coffee Maker"},
        },
    ]

    res = hass_list_entities()
    assert res["success"] is True
    assert res["total_matched"] == 3

    # Filter by domain
    res_domain = hass_list_entities(domain="switch")
    assert res_domain["total_matched"] == 1
    assert res_domain["entities"][0]["entity_id"] == "switch.coffee_maker"

    # Search
    res_search = hass_list_entities(search="kitchen")
    assert res_search["total_matched"] == 1
    assert res_search["entities"][0]["entity_id"] == "light.kitchen_ceiling"


@patch("mcp_homeassistant.api_client.HomeAssistantClient.get_state")
def test_hass_get_state(mock_get_state):
    mock_get_state.return_value = {
        "entity_id": "light.bedroom",
        "state": "on",
        "attributes": {"brightness": 128},
    }
    res = hass_get_state("light.bedroom")
    assert res["success"] is True
    assert res["entity"]["state"] == "on"


@patch("mcp_homeassistant.api_client.HomeAssistantClient.set_state")
def test_hass_set_state(mock_set_state):
    mock_set_state.return_value = {"entity_id": "sensor.test", "state": "42"}
    res = hass_set_state("sensor.test", "42")
    assert res["success"] is True
    assert res["entity"]["state"] == "42"


@patch("mcp_homeassistant.api_client.HomeAssistantClient.call_service")
def test_hass_service_calls(mock_call):
    mock_call.return_value = [{"entity_id": "light.kitchen", "state": "on"}]

    res_on = hass_turn_on("light.kitchen", brightness=255)
    assert res_on["success"] is True

    res_off = hass_turn_off("light.kitchen")
    assert res_off["success"] is True

    res_toggle = hass_toggle("light.kitchen")
    assert res_toggle["success"] is True


@patch("mcp_homeassistant.api_client.HomeAssistantClient.call_service")
def test_hass_trigger_automation(mock_call):
    mock_call.return_value = []
    res = hass_trigger_automation("automation.night_mode")
    assert res["success"] is True
    assert res["entity_id"] == "automation.night_mode"


@patch("mcp_homeassistant.api_client.HomeAssistantClient.call_service")
def test_hass_reload_automations(mock_call):
    mock_call.return_value = []
    res = hass_reload_automations()
    assert res["success"] is True
    assert "reloaded successfully" in res["message"]


@patch("mcp_homeassistant.api_client.HomeAssistantClient.render_template")
def test_hass_render_template(mock_render):
    mock_render.return_value = "Hello World"
    res = hass_render_template("{{ 'Hello World' }}")
    assert res["success"] is True
    assert res["rendered"] == "Hello World"


@patch("mcp_homeassistant.ssh_client.HomeAssistantSSHClient.read_file")
def test_hass_read_config_file(mock_read):
    mock_read.return_value = "homeassistant:\n  name: Test Home\n"
    res = hass_read_config_file("configuration.yaml")
    assert res["success"] is True
    assert "Test Home" in res["content"]


@patch("mcp_homeassistant.ssh_client.HomeAssistantSSHClient.write_file")
@patch("mcp_homeassistant.tools.config_mgmt.hass_check_config")
def test_hass_write_config_file(mock_check, mock_write):
    mock_write.return_value = {
        "path": "/config/automations.yaml",
        "bytes_written": "50",
        "backup_path": "/config/automations.yaml.bak_123",
    }
    mock_check.return_value = {"success": True, "is_valid": True}

    res = hass_write_config_file("automations.yaml", "- id: '123'\n  alias: Test\n")
    assert res["success"] is True
    assert res["write_details"]["backup_path"] == "/config/automations.yaml.bak_123"


def test_hass_write_config_file_invalid_yaml():
    res = hass_write_config_file("automations.yaml", "key: [invalid: yaml")
    assert res["success"] is False
    assert "YAML syntax validation error" in res["error"]
