"""MCP tools for listing and calling Home Assistant services."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from mcp_homeassistant.api_client import HomeAssistantAPIError, HomeAssistantClient


def hass_list_services(domain: Optional[str] = None) -> Dict[str, Any]:
    """List available Home Assistant services and their expected parameters.

    Args:
        domain: Optional domain filter (e.g. 'light', 'climate', 'media_player', 'automation', 'notify').

    Returns:
        Dictionary of domains and their registered services with descriptions and fields.
    """
    client = HomeAssistantClient()
    try:
        services_data = client.get_services()
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}

    clean_domain = domain.strip().lower() if domain else None
    matched_services: List[Dict[str, Any]] = []

    for entry in services_data:
        curr_domain = entry.get("domain", "")
        if clean_domain and curr_domain.lower() != clean_domain:
            continue
        matched_services.append(entry)

    return {
        "success": True,
        "count": len(matched_services),
        "services": matched_services,
    }


def hass_call_service(
    domain: str,
    service: str,
    service_data: Optional[Dict[str, Any]] = None,
    target: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Call any Home Assistant service (e.g. light.turn_on, climate.set_temperature, notify.notify).

    Args:
        domain: Service domain (e.g. 'light', 'switch', 'climate', 'cover', 'media_player', 'automation').
        service: Service action name (e.g. 'turn_on', 'turn_off', 'set_temperature', 'trigger').
        service_data: Optional payload parameters (e.g. {'brightness': 255, 'color_temp': 300}).
        target: Optional target specification (e.g. {'entity_id': 'light.kitchen'} or {'area_id': 'living_room'}).

    Returns:
        Service call result or changed states.
    """
    if not domain or not service:
        return {
            "success": False,
            "error": "Both 'domain' and 'service' arguments are required.",
        }

    client = HomeAssistantClient()
    try:
        res = client.call_service(
            domain=domain.strip(),
            service=service.strip(),
            service_data=service_data,
            target=target,
        )
        return {
            "success": True,
            "domain": domain,
            "service": service,
            "result": res,
        }
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}


def hass_turn_on(entity_id: str, **kwargs: Any) -> Dict[str, Any]:
    """Turn on a light, switch, fan, script, or other controllable Home Assistant entity.

    Args:
        entity_id: Entity ID to turn on (e.g. 'light.kitchen', 'switch.garden_pump').
        **kwargs: Optional additional parameters (e.g. brightness, rgb_color, transition).

    Returns:
        Service execution status.
    """
    clean_id = entity_id.strip()
    domain = clean_id.split(".")[0] if "." in clean_id else "homeassistant"
    # Use generic homeassistant.turn_on or domain specific turn_on
    target = {"entity_id": clean_id}
    data = dict(kwargs)
    return hass_call_service(domain=domain, service="turn_on", service_data=data, target=target)


def hass_turn_off(entity_id: str) -> Dict[str, Any]:
    """Turn off a light, switch, fan, or other controllable Home Assistant entity.

    Args:
        entity_id: Entity ID to turn off (e.g. 'light.kitchen', 'switch.garden_pump').

    Returns:
        Service execution status.
    """
    clean_id = entity_id.strip()
    domain = clean_id.split(".")[0] if "." in clean_id else "homeassistant"
    target = {"entity_id": clean_id}
    return hass_call_service(domain=domain, service="turn_off", target=target)


def hass_toggle(entity_id: str) -> Dict[str, Any]:
    """Toggle the on/off state of a light, switch, or other toggleable Home Assistant entity.

    Args:
        entity_id: Entity ID to toggle (e.g. 'light.living_room', 'switch.heater').

    Returns:
        Service execution status.
    """
    clean_id = entity_id.strip()
    domain = clean_id.split(".")[0] if "." in clean_id else "homeassistant"
    target = {"entity_id": clean_id}
    return hass_call_service(domain=domain, service="toggle", target=target)
