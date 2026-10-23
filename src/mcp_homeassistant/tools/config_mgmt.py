"""MCP tools for managing Home Assistant YAML configuration files and validating configs."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

import yaml

from mcp_homeassistant.api_client import HomeAssistantAPIError, HomeAssistantClient
from mcp_homeassistant.config import get_config
from mcp_homeassistant.ssh_client import HomeAssistantSSHClient, SSHClientError

logger = logging.getLogger(__name__)


def hass_read_config_file(filename: str) -> Dict[str, Any]:
    """Read a configuration file (YAML, JSON, text) from Home Assistant configuration directory.

    Args:
        filename: Relative filename (e.g. 'configuration.yaml', 'automations.yaml', 'scripts.yaml')
                 or absolute path.

    Returns:
        Dictionary containing file contents, path, and size.
    """
    config = get_config()
    if not config.ssh_enabled:
        return {
            "success": False,
            "error": "SSH management is disabled. Reading configuration files requires SSH access.",
        }

    ssh = HomeAssistantSSHClient(config)
    try:
        content = ssh.read_file(filename)
        resolved_path = ssh.resolve_path(filename)
        return {
            "success": True,
            "path": resolved_path,
            "size": len(content.encode("utf-8")),
            "content": content,
        }
    except SSHClientError as exc:
        return {"success": False, "error": str(exc)}


def hass_write_config_file(
    filename: str,
    content: str,
    backup: bool = True,
    validate_yaml: bool = True,
) -> Dict[str, Any]:
    """Write or update a configuration file on the Home Assistant host with safety checks and backups.

    Args:
        filename: Relative filename (e.g. 'configuration.yaml', 'automations.yaml', 'scripts.yaml')
                 or absolute path.
        content: The text content to write.
        backup: Whether to create an automatic timestamped backup file before overwriting (default: True).
        validate_yaml: Whether to parse the content as YAML locally before writing to prevent syntax corruption (default: True).

    Returns:
        Status dictionary with path, backup path, and config check results.
    """
    config = get_config()
    if config.readonly:
        return {
            "success": False,
            "error": "Server is in read-only mode (HASS_READONLY=true). Writing config files is blocked.",
        }

    if not config.ssh_enabled:
        return {
            "success": False,
            "error": "SSH management is disabled. Writing configuration files requires SSH access.",
        }

    # Validate YAML syntax locally if requested and filename ends with .yaml / .yml
    if validate_yaml and (filename.endswith(".yaml") or filename.endswith(".yml")):
        try:
            # We use SafeLoader, but Home Assistant has custom tags (!include, !secret, etc.).
            # We add dummy constructors to ignore custom HA tags during basic syntax validation.
            class HASafeLoader(yaml.SafeLoader):
                pass

            def dummy_constructor(loader: yaml.Loader, node: yaml.Node) -> str:
                return str(getattr(node, "value", ""))

            for tag in [
                "!include",
                "!secret",
                "!include_dir_list",
                "!include_dir_named",
                "!include_dir_merge_list",
                "!include_dir_merge_named",
                "!env_var",
            ]:
                HASafeLoader.add_constructor(tag, dummy_constructor)

            yaml.load(content, Loader=HASafeLoader)
        except Exception as exc:
            return {
                "success": False,
                "error": f"YAML syntax validation error: {exc}. The file was NOT written.",
            }

    ssh = HomeAssistantSSHClient(config)
    try:
        write_res = ssh.write_file(filename, content, backup=backup)
    except SSHClientError as exc:
        return {"success": False, "error": str(exc)}

    # Perform Home Assistant configuration check to verify validity
    check_res = hass_check_config()

    return {
        "success": True,
        "write_details": write_res,
        "config_check": check_res,
    }


def hass_list_config_files(subdirectory: str = "") -> Dict[str, Any]:
    """List configuration files and directories inside the Home Assistant config directory.

    Args:
        subdirectory: Optional subdirectory inside config (e.g. 'custom_components', 'blueprints', 'packages').

    Returns:
        List of files and directories with metadata.
    """
    config = get_config()
    if not config.ssh_enabled:
        return {
            "success": False,
            "error": "SSH management is disabled. Listing config files requires SSH access.",
        }

    ssh = HomeAssistantSSHClient(config)
    try:
        entries = ssh.list_dir(subdirectory)
        return {
            "success": True,
            "directory": ssh.resolve_path(subdirectory) if subdirectory else config.config_dir,
            "count": len(entries),
            "entries": entries,
        }
    except SSHClientError as exc:
        return {"success": False, "error": str(exc)}


def hass_check_config() -> Dict[str, Any]:
    """Validate Home Assistant core configuration using both REST API and HA CLI checks.

    Returns:
        Validation results, errors if any, and overall validity boolean.
    """
    config = get_config()
    api_result: Dict[str, Any] = {}
    cli_result: Dict[str, Any] = {}
    is_valid = True
    errors: List[str] = []

    # 1. Try REST API check
    if config.is_api_configured:
        client = HomeAssistantClient(config)
        try:
            res = client.check_config()
            api_result = res
            status = res.get("result", "")
            if status != "valid":
                is_valid = False
                if "errors" in res and res["errors"]:
                    errors.append(str(res["errors"]))
        except HomeAssistantAPIError as exc:
            api_result = {"error": str(exc)}

    # 2. Try 'ha core check' via SSH if available
    if config.ssh_enabled:
        ssh = HomeAssistantSSHClient(config)
        try:
            exit_code, stdout, stderr = ssh.run_ha_cli("core check")
            cli_result = {
                "exit_code": exit_code,
                "stdout": stdout.strip(),
                "stderr": stderr.strip(),
            }
            if exit_code != 0:
                is_valid = False
                err_msg = stderr.strip() or stdout.strip()
                if err_msg:
                    errors.append(f"ha core check: {err_msg}")
        except Exception as exc:
            cli_result = {"error": str(exc)}

    return {
        "success": True,
        "is_valid": is_valid,
        "errors": errors if errors else None,
        "api_check": api_result,
        "cli_check": cli_result if cli_result else None,
    }
