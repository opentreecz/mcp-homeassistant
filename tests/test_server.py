"""Unit tests for FastMCP server tool registration."""

import pytest

from mcp_homeassistant.server import mcp


@pytest.mark.asyncio
async def test_server_registered_tools():
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    expected = {
        "hass_list_entities",
        "hass_get_state",
        "hass_set_state",
        "hass_list_services",
        "hass_call_service",
        "hass_turn_on",
        "hass_turn_off",
        "hass_toggle",
        "hass_trigger_automation",
        "hass_reload_automations",
        "hass_reload_scripts",
        "hass_reload_core",
        "hass_read_config_file",
        "hass_write_config_file",
        "hass_list_config_files",
        "hass_check_config",
        "hass_get_system_info",
        "hass_get_error_logs",
        "hass_restart",
        "hass_render_template",
        "hass_ha_cli",
        "hass_ssh_command",
    }
    assert expected.issubset(tool_names)
    assert len(tools) == 22
