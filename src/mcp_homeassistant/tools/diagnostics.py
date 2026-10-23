"""MCP tools for diagnostics, templates, system health, and HA CLI commands."""

from __future__ import annotations

import logging
from typing import Any, Dict

from mcp_homeassistant.api_client import HomeAssistantAPIError, HomeAssistantClient
from mcp_homeassistant.config import get_config
from mcp_homeassistant.ssh_client import HomeAssistantSSHClient, SSHClientError

logger = logging.getLogger(__name__)


def hass_get_system_info() -> Dict[str, Any]:
    """Retrieve comprehensive system information, version, components, and OS status.

    Returns:
        System details including Home Assistant version, config directory, time zone, and supervisor status.
    """
    config = get_config()
    client = HomeAssistantClient(config)
    info: Dict[str, Any] = {
        "config_mode": "configured" if config.is_api_configured else "unconfigured"
    }

    try:
        core_config = client.get_config()
        info["core"] = {
            "version": core_config.get("version"),
            "location_name": core_config.get("location_name"),
            "time_zone": core_config.get("time_zone"),
            "unit_system": core_config.get("unit_system"),
            "config_dir": core_config.get("config_dir"),
            "components_count": len(core_config.get("components", [])),
            "state": core_config.get("state"),
        }
    except HomeAssistantAPIError as exc:
        info["core_error"] = str(exc)

    try:
        supervisor_info = client.get_supervisor_info()
        if supervisor_info:
            info["supervisor"] = supervisor_info
    except Exception:
        pass

    # SSH / Host checks if enabled
    if config.ssh_enabled:
        ssh = HomeAssistantSSHClient(config)
        try:
            exit_code, stdout, _ = ssh.run_ha_cli("host info", timeout=10.0)
            if exit_code == 0:
                info["host_ha_cli"] = stdout.strip()
        except Exception:
            pass

    return {
        "success": True,
        "system_info": info,
    }


def hass_get_error_logs(tail_lines: int = 100) -> Dict[str, Any]:
    """Retrieve recent error and warning logs from Home Assistant.

    Args:
        tail_lines: Number of lines to return from the end of the log (default: 100).

    Returns:
        Log text and source of logs.
    """
    config = get_config()
    logs_text = ""
    source = "rest_api"

    # 1. Try REST API error log
    if config.is_api_configured:
        client = HomeAssistantClient(config)
        try:
            logs_text = client.get_error_log()
        except HomeAssistantAPIError as exc:
            logs_text = f"API error: {exc}\n"

    # 2. If empty or SSH preferred/available, try home-assistant.log via SSH
    if (not logs_text or "API error" in logs_text) and config.ssh_enabled:
        ssh = HomeAssistantSSHClient(config)
        try:
            exit_code, stdout, _ = ssh.run_command(
                f"tail -n {tail_lines} {config.config_dir}/home-assistant.log"
            )
            if exit_code == 0 and stdout:
                logs_text = stdout
                source = "ssh_home-assistant.log"
        except Exception:
            pass

    # Truncate to tail_lines
    lines = logs_text.splitlines()
    if len(lines) > tail_lines:
        lines = lines[-tail_lines:]
        logs_text = "\n".join(lines)

    return {
        "success": True,
        "source": source,
        "line_count": len(lines),
        "logs": logs_text,
    }


def hass_restart(force: bool = False) -> Dict[str, Any]:
    """Restart Home Assistant Core with pre-flight configuration validation.

    Args:
        force: If True, restarts even if configuration validation returns warnings.
               If False (default), aborts restart when config validation fails.

    Returns:
        Restart status and validation report.
    """
    config = get_config()
    if config.readonly:
        return {
            "success": False,
            "error": "Server is in read-only mode (HASS_READONLY=true). Restart is blocked.",
        }

    # Pre-flight check
    from mcp_homeassistant.tools.config_mgmt import hass_check_config

    check_res = hass_check_config()

    if not check_res.get("is_valid", False) and not force:
        return {
            "success": False,
            "error": "Configuration check failed! Restart aborted to prevent boot failure.",
            "config_check": check_res,
            "hint": "Fix configuration errors or pass force=True to restart anyway.",
        }

    # Attempt restart via REST API
    client = HomeAssistantClient(config)
    try:
        res = client.call_service(domain="homeassistant", service="restart")
        return {
            "success": True,
            "method": "rest_api",
            "message": "Home Assistant restart command issued successfully.",
            "result": res,
        }
    except HomeAssistantAPIError:
        pass

    # Fallback to 'ha core restart' via SSH
    if config.ssh_enabled:
        ssh = HomeAssistantSSHClient(config)
        try:
            exit_code, stdout, stderr = ssh.run_ha_cli("core restart", timeout=30.0)
            if exit_code == 0:
                return {
                    "success": True,
                    "method": "ha_cli_ssh",
                    "message": "Home Assistant restarted via 'ha core restart'.",
                    "stdout": stdout.strip(),
                }
            return {
                "success": False,
                "method": "ha_cli_ssh",
                "error": stderr.strip() or stdout.strip(),
            }
        except SSHClientError as exc:
            return {"success": False, "error": f"SSH restart failed: {exc}"}

    return {
        "success": False,
        "error": "Could not issue restart command via REST API or SSH.",
    }


def hass_render_template(template: str) -> Dict[str, Any]:
    """Render a Jinja2 template against Home Assistant's state engine.

    Example template: "{{ states('light.living_room') }}" or
    "There are {{ states.light | selectattr('state', 'eq', 'on') | list | count }} lights on."

    Args:
        template: Jinja2 template string.

    Returns:
        Rendered string result.
    """
    if not template:
        return {"success": False, "error": "Template string cannot be empty."}

    client = HomeAssistantClient()
    try:
        rendered = client.render_template(template)
        return {
            "success": True,
            "rendered": rendered,
        }
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}


def hass_ha_cli(command: str) -> Dict[str, Any]:
    """Execute a Home Assistant ('ha') CLI command via SSH (e.g. 'core info', 'supervisor info', 'backups list').

    Args:
        command: Subcommand for 'ha' CLI (e.g. 'core check', 'host info', 'supervisor logs', 'backups list').

    Returns:
        Command exit code, stdout, and stderr.
    """
    config = get_config()
    if not config.ssh_enabled:
        return {
            "success": False,
            "error": "SSH management is disabled. Running 'ha' CLI commands requires SSH access.",
        }

    ssh = HomeAssistantSSHClient(config)
    try:
        exit_code, stdout, stderr = ssh.run_ha_cli(command)
        return {
            "success": exit_code == 0,
            "command": f"ha {command.strip()}",
            "exit_code": exit_code,
            "stdout": stdout.strip(),
            "stderr": stderr.strip(),
        }
    except SSHClientError as exc:
        return {"success": False, "error": str(exc)}


def hass_ssh_command(command: str) -> Dict[str, Any]:
    """Execute a shell command over SSH on the Home Assistant host.

    Args:
        command: Shell command string to execute.

    Returns:
        Execution exit code, stdout, and stderr.
    """
    config = get_config()
    if not config.ssh_enabled:
        return {
            "success": False,
            "error": "SSH management is disabled. Running shell commands requires SSH access.",
        }

    ssh = HomeAssistantSSHClient(config)
    try:
        exit_code, stdout, stderr = ssh.run_command(command)
        return {
            "success": exit_code == 0,
            "command": command.strip(),
            "exit_code": exit_code,
            "stdout": stdout.strip(),
            "stderr": stderr.strip(),
        }
    except SSHClientError as exc:
        return {"success": False, "error": str(exc)}
