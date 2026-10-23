"""Home Assistant REST API client."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import requests

from .config import Config, get_config

logger = logging.getLogger(__name__)


class HomeAssistantAPIError(Exception):
    """Exception raised when Home Assistant REST API returns an error or fails."""

    def __init__(
        self, message: str, status_code: Optional[int] = None, response_text: Optional[str] = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response_text = response_text


class HomeAssistantClient:
    """Client for interacting with Home Assistant REST API."""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.config.token}",
                "Content-Type": "application/json",
            }
        )

    def _url(self, path: str) -> str:
        clean_path = path.lstrip("/")
        return f"{self.config.url}/{clean_path}"

    def request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Any] = None,
        raw_text: bool = False,
    ) -> Any:
        """Execute HTTP request against Home Assistant API."""
        if not self.config.token:
            raise HomeAssistantAPIError(
                "HASS_TOKEN is not configured. Please set HASS_TOKEN in environment or .env file."
            )

        url = self._url(path)
        try:
            resp = self.session.request(
                method=method,
                url=url,
                params=params,
                json=json_data,
                timeout=self.config.timeout,
                verify=self.config.verify_ssl,
            )
        except requests.exceptions.SSLError as exc:
            raise HomeAssistantAPIError(
                f"SSL verification failed when connecting to {url}: {exc}. "
                "If using a self-signed certificate, set HASS_VERIFY_SSL=false."
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            raise HomeAssistantAPIError(
                f"Failed to connect to Home Assistant at {url}: {exc}"
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise HomeAssistantAPIError(
                f"Request to Home Assistant at {url} timed out after {self.config.timeout}s"
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise HomeAssistantAPIError(f"HTTP request failed: {exc}") from exc

        if not resp.ok:
            error_msg = f"Home Assistant API returned HTTP {resp.status_code} for {method} {path}"
            try:
                err_json = resp.json()
                if isinstance(err_json, dict) and "message" in err_json:
                    error_msg += f": {err_json['message']}"
            except Exception:
                if resp.text:
                    error_msg += f": {resp.text.strip()[:300]}"
            raise HomeAssistantAPIError(
                error_msg, status_code=resp.status_code, response_text=resp.text
            )

        if raw_text:
            return resp.text

        if resp.status_code == 204 or not resp.content:
            return {}

        content_type = resp.headers.get("Content-Type", "")
        if "application/json" in content_type:
            try:
                return resp.json()
            except Exception as exc:
                raise HomeAssistantAPIError(
                    f"Failed to parse JSON response from {path}: {exc}"
                ) from exc

        return resp.text

    def check_api(self) -> Dict[str, Any]:
        """Check API connectivity (GET /api/)."""
        return self.request("GET", "api/")

    def get_config(self) -> Dict[str, Any]:
        """Fetch Home Assistant core configuration (GET /api/config)."""
        return self.request("GET", "api/config")

    def get_discovery_info(self) -> Dict[str, Any]:
        """Fetch discovery information (GET /api/discovery_info)."""
        return self.request("GET", "api/discovery_info")

    def get_states(self) -> List[Dict[str, Any]]:
        """Fetch all entity states (GET /api/states)."""
        data = self.request("GET", "api/states")
        return data if isinstance(data, list) else []

    def get_state(self, entity_id: str) -> Dict[str, Any]:
        """Fetch state for a single entity (GET /api/states/<entity_id>)."""
        return self.request("GET", f"api/states/{entity_id}")

    def set_state(
        self, entity_id: str, state: str, attributes: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Set or update state for an entity (POST /api/states/<entity_id>)."""
        if self.config.readonly:
            raise HomeAssistantAPIError(
                "Server is running in read-only mode (HASS_READONLY=true). State change blocked."
            )
        payload: Dict[str, Any] = {"state": state}
        if attributes is not None:
            payload["attributes"] = attributes
        return self.request("POST", f"api/states/{entity_id}", json_data=payload)

    def get_services(self) -> List[Dict[str, Any]]:
        """List registered domains and services (GET /api/services)."""
        data = self.request("GET", "api/services")
        return data if isinstance(data, list) else []

    def call_service(
        self,
        domain: str,
        service: str,
        service_data: Optional[Dict[str, Any]] = None,
        target: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Call a service (POST /api/services/<domain>/<service>)."""
        if self.config.readonly:
            raise HomeAssistantAPIError(
                f"Server is running in read-only mode (HASS_READONLY=true). Service call {domain}.{service} blocked."
            )
        payload = dict(service_data or {})
        if target:
            if "target" in payload and isinstance(payload["target"], dict):
                payload["target"].update(target)
            else:
                payload["target"] = target

        result = self.request("POST", f"api/services/{domain}/{service}", json_data=payload)
        return result if isinstance(result, list) else [result] if result else []

    def get_events(self) -> List[Dict[str, Any]]:
        """List event listeners (GET /api/events)."""
        data = self.request("GET", "api/events")
        return data if isinstance(data, list) else []

    def fire_event(
        self, event_type: str, event_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Fire an event (POST /api/events/<event_type>)."""
        if self.config.readonly:
            raise HomeAssistantAPIError(
                f"Server is running in read-only mode (HASS_READONLY=true). Firing event '{event_type}' blocked."
            )
        return self.request("POST", f"api/events/{event_type}", json_data=event_data or {})

    def check_config(self) -> Dict[str, Any]:
        """Validate core configuration without restarting (POST /api/config/core/check_config)."""
        return self.request("POST", "api/config/core/check_config")

    def render_template(self, template: str) -> str:
        """Render a Jinja2 template string using Home Assistant template engine (POST /api/template)."""
        result = self.request(
            "POST", "api/template", json_data={"template": template}, raw_text=True
        )
        return str(result)

    def get_error_log(self) -> str:
        """Retrieve recent error log contents (GET /api/error_log)."""
        return self.request("GET", "api/error_log", raw_text=True)

    def get_history(
        self,
        entity_ids: Optional[List[str]] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        minimal_response: bool = False,
    ) -> List[Any]:
        """Fetch historical states (GET /api/history/period/<timestamp>)."""
        path = f"api/history/period/{start_time}" if start_time else "api/history/period"
        params: Dict[str, Any] = {}
        if entity_ids:
            params["filter_entity_id"] = ",".join(entity_ids)
        if end_time:
            params["end_time"] = end_time
        if minimal_response:
            params["minimal_response"] = "true"
        data = self.request("GET", path, params=params if params else None)
        return data if isinstance(data, list) else []

    def get_logbook(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        entity_id: Optional[str] = None,
    ) -> List[Any]:
        """Fetch logbook entries (GET /api/logbook/<timestamp>)."""
        path = f"api/logbook/{start_time}" if start_time else "api/logbook"
        params: Dict[str, Any] = {}
        if end_time:
            params["end_time"] = end_time
        if entity_id:
            params["entity"] = entity_id
        data = self.request("GET", path, params=params if params else None)
        return data if isinstance(data, list) else []

    def get_supervisor_info(self) -> Optional[Dict[str, Any]]:
        """Fetch Supervisor info if running under HAOS / Supervised (GET /api/hassio/info)."""
        try:
            res = self.request("GET", "api/hassio/info")
            if isinstance(res, dict) and "data" in res:
                return res["data"]
            return res if isinstance(res, dict) else None
        except HomeAssistantAPIError:
            return None
