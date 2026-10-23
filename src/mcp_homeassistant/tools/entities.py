"""MCP tools for inspecting and managing Home Assistant entities and states."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from mcp_homeassistant.api_client import HomeAssistantAPIError, HomeAssistantClient


def hass_list_entities(
    domain: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> Dict[str, Any]:
    """List entity states from Home Assistant with optional domain filtering and text search.

    Args:
        domain: Optional domain filter (e.g. 'light', 'switch', 'sensor', 'climate', 'automation').
        search: Optional case-insensitive substring to filter entity_id or friendly_name.
        limit: Maximum number of entities to return (default: 100).

    Returns:
        Dictionary containing total count, returned count, and list of entity summaries.
    """
    client = HomeAssistantClient()
    try:
        states = client.get_states()
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}

    results: List[Dict[str, Any]] = []
    clean_domain = domain.strip().lower() if domain else None
    clean_search = search.strip().lower() if search else None

    for item in states:
        entity_id = item.get("entity_id", "")
        item_domain = entity_id.split(".")[0] if "." in entity_id else ""
        attributes = item.get("attributes", {})
        friendly_name = attributes.get("friendly_name", "")

        if clean_domain and item_domain != clean_domain:
            continue

        if clean_search:
            match_id = clean_search in entity_id.lower()
            match_name = clean_search in str(friendly_name).lower()
            if not (match_id or match_name):
                continue

        results.append(
            {
                "entity_id": entity_id,
                "state": item.get("state"),
                "friendly_name": friendly_name,
                "domain": item_domain,
                "device_class": attributes.get("device_class"),
                "unit_of_measurement": attributes.get("unit_of_measurement"),
                "last_changed": item.get("last_changed"),
            }
        )

    total_matched = len(results)
    limited_results = results[:limit]

    return {
        "success": True,
        "total_matched": total_matched,
        "returned": len(limited_results),
        "limit": limit,
        "entities": limited_results,
    }


def hass_get_state(entity_id: str) -> Dict[str, Any]:
    """Retrieve the full detailed state and attributes of a specific Home Assistant entity.

    Args:
        entity_id: The entity ID (e.g. 'light.living_room', 'sensor.outdoor_temperature').

    Returns:
        Dictionary containing current state, all attributes, and timestamps.
    """
    if not entity_id or "." not in entity_id:
        return {
            "success": False,
            "error": f"Invalid entity_id: '{entity_id}'. Must be in 'domain.name' format.",
        }

    client = HomeAssistantClient()
    try:
        state_data = client.get_state(entity_id.strip())
        return {
            "success": True,
            "entity": state_data,
        }
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}


def hass_set_state(
    entity_id: str,
    state: str,
    attributes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Manually set or update an entity state representation in Home Assistant.

    Note: This sets the representation in Home Assistant's state machine. To command a physical
    device, use 'hass_call_service' or 'hass_turn_on'/'hass_turn_off' instead.

    Args:
        entity_id: Target entity ID (e.g. 'input_boolean.test_mode' or 'sensor.custom_value').
        state: State string to assign (e.g. 'on', 'off', '21.5').
        attributes: Optional dictionary of attributes to set.

    Returns:
        Updated entity state object.
    """
    if not entity_id or "." not in entity_id:
        return {
            "success": False,
            "error": f"Invalid entity_id: '{entity_id}'. Must be in 'domain.name' format.",
        }

    client = HomeAssistantClient()
    try:
        result = client.set_state(entity_id.strip(), state=str(state), attributes=attributes)
        return {
            "success": True,
            "entity": result,
        }
    except HomeAssistantAPIError as exc:
        return {"success": False, "error": str(exc)}
