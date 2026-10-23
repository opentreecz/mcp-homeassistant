"""Home Assistant MCP Server main entry point."""

from __future__ import annotations

import argparse
import logging
import os
import sys

from mcp.server.fastmcp import FastMCP

from mcp_homeassistant import __version__
from mcp_homeassistant.config import get_config
from mcp_homeassistant.tools import (
    hass_call_service,
    hass_check_config,
    hass_get_error_logs,
    hass_get_state,
    hass_get_system_info,
    hass_ha_cli,
    hass_list_config_files,
    hass_list_entities,
    hass_list_services,
    hass_read_config_file,
    hass_reload_automations,
    hass_reload_core,
    hass_reload_scripts,
    hass_render_template,
    hass_restart,
    hass_set_state,
    hass_ssh_command,
    hass_toggle,
    hass_trigger_automation,
    hass_turn_off,
    hass_turn_on,
    hass_write_config_file,
)

logger = logging.getLogger("mcp_homeassistant")

INSTRUCTIONS = """
This MCP server provides full management, control, configuration, and diagnostics for Home Assistant
over HTTP/HTTPS REST API and SSH.

Available capabilities:
1. Entities & States:
   - hass_list_entities: Browse entities, filter by domain (e.g. 'light', 'climate', 'sensor', 'automation'), and search.
   - hass_get_state: Inspect current state, attributes, and last updated timestamps.
   - hass_set_state: Update state values for testing or virtual entities.

2. Services & Control:
   - hass_list_services: Inspect available services, schema fields, and targets.
   - hass_call_service: Invoke any Home Assistant action/service with parameters.
   - hass_turn_on, hass_turn_off, hass_toggle: Convenient entity switching helpers.

3. Automations & Scripts:
   - hass_trigger_automation: Trigger an automation immediately.
   - hass_reload_automations, hass_reload_scripts, hass_reload_core: Apply YAML changes without restarting.

4. Configuration Management (SSH & REST):
   - hass_read_config_file: View configuration.yaml, automations.yaml, scripts.yaml, etc.
   - hass_write_config_file: Edit YAML files with automatic timestamped backup and syntax validation.
   - hass_list_config_files: Browse files and subdirectories in the config directory.
   - hass_check_config: Validate configuration syntax and integrity before applying or restarting.

5. Diagnostics & Host Management (HAOS & Shell):
   - hass_get_system_info: System status, version, components, supervisor health.
   - hass_get_error_logs: View recent errors, warnings, and log messages.
   - hass_restart: Safely restart Home Assistant Core (runs pre-flight check_config first).
   - hass_render_template: Test and evaluate Jinja2 template expressions against current state.
   - hass_ha_cli: Execute 'ha' CLI subcommands (e.g. 'core info', 'host reboot', 'backups list').
   - hass_ssh_command: Execute host shell commands (protected when HASS_READONLY=true).
"""

mcp = FastMCP(
    name="homeassistant-mcp",
    instructions=INSTRUCTIONS,
)

# Register entity tools
mcp.tool()(hass_list_entities)
mcp.tool()(hass_get_state)
mcp.tool()(hass_set_state)

# Register service tools
mcp.tool()(hass_list_services)
mcp.tool()(hass_call_service)
mcp.tool()(hass_turn_on)
mcp.tool()(hass_turn_off)
mcp.tool()(hass_toggle)

# Register automation tools
mcp.tool()(hass_trigger_automation)
mcp.tool()(hass_reload_automations)
mcp.tool()(hass_reload_scripts)
mcp.tool()(hass_reload_core)

# Register config management tools
mcp.tool()(hass_read_config_file)
mcp.tool()(hass_write_config_file)
mcp.tool()(hass_list_config_files)
mcp.tool()(hass_check_config)

# Register diagnostics tools
mcp.tool()(hass_get_system_info)
mcp.tool()(hass_get_error_logs)
mcp.tool()(hass_restart)
mcp.tool()(hass_render_template)
mcp.tool()(hass_ha_cli)
mcp.tool()(hass_ssh_command)


def main() -> None:
    """Run Home Assistant MCP server."""
    parser = argparse.ArgumentParser(description="Home Assistant MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default=os.getenv("MCP_TRANSPORT", "stdio"),
        help="MCP transport protocol (default: stdio)",
    )
    parser.add_argument(
        "--log-level",
        default=os.getenv("LOG_LEVEL", "INFO"),
        help="Logging level (default: INFO)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
    )

    config = get_config()
    logger.info("Starting Home Assistant MCP Server v%s", __version__)
    logger.info("Target URL: %s (API configured: %s)", config.url, config.is_api_configured)
    logger.info("SSH host: %s (SSH enabled: %s)", config.ssh_host, config.ssh_enabled)
    logger.info("Read-only mode: %s", config.readonly)

    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
