"""MCP tools for managing and reloading automations and scripts in Home Assistant."""

from __future__ import annotations

from typing import Any, Dict

from mcp_homeassistant.api_client import HomeAssistantAPIError, HomeAssistantClient


def hass_trigger_automation(entity_id: str, skip_condition: bool = True) -> Dict[str, Any]:
    """Trigger a Home Assistant automation immediately.

    Args:
        entity_id: The automation entity ID (e.g. 'automation.evening_lighting').
        skip_condition: Whether to bypass conditions and run actions directly (default: True).

    Returns:
        Result of the trigger service call.
    """
    clean_id = entity_id.strip()
    if not clean_id.startswith("automation."):
        clean_id = f"automation.{clean_id}"

    client = HomeAssistantClient()
    try:
        res = client.call_service(
            domain="automation",
            service="trigger",
            service_data={"skip_condition": skip_condition},
            target={"entity_id": clean_id},
        )
        return {
            "success": True,
            "entity_id": clean_id,
            "skip_condition": skip_condition,
            "result": res,
        }
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}


def hass_reload_automations() -> Dict[str, Any]:
    """Reload all automations from YAML without restarting Home Assistant."""
    client = HomeAssistantClient()
    try:
        res = client.call_service(domain="automation", service="reload")
        return {"success": True, "message": "Automations reloaded successfully.", "result": res}
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}


def hass_reload_scripts() -> Dict[str, Any]:
    """Reload all scripts from YAML without restarting Home Assistant."""
    client = HomeAssistantClient()
    try:
        res = client.call_service(domain="script", service="reload")
        return {"success": True, "message": "Scripts reloaded successfully.", "result": res}
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}


def hass_reload_core() -> Dict[str, Any]:
    """Reload core configuration, groups, scenes, and custom themes without restarting."""
    client = HomeAssistantClient()
    try:
        # homeassistant.reload_all reloads core configs, scripts, automations, etc.
        res = client.call_service(domain="homeassistant", service="reload_all")
        return {
            "success": True,
            "message": "All re-loadable core components reloaded successfully.",
            "result": res,
        }
    except HomeAssistantAPIError:
        # Fallback to reload_core_config
        try:
            res = client.call_service(domain="homeassistant", service="reload_core_config")
            return {
                "success": True,
                "message": "Core configuration reloaded successfully.",
                "result": res,
            }
        except HomeAssistantAPIError as exc:
            return {"success": False, "error": str(exc)}
