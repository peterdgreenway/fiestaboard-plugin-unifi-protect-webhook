"""
UniFi Protect Webhook plugin for FiestaBoard.

Receives HTTP POST (or GET) webhooks from UniFi Protect Alarm Manager and
fires a high-priority trigger so the alarm message appears on the Vestaboard
immediately. Also exposes the most recent alarm as template variables.
"""

from __future__ import annotations

import hmac
import logging
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.plugins.base import PluginBase, PluginResult, TriggerResult
from src.triggers import TriggerPriority

logger = logging.getLogger(__name__)

PRIORITY_MAP = {
    "normal": TriggerPriority.NORMAL,
    "high": TriggerPriority.HIGH,
    "urgent": TriggerPriority.URGENT,
}


class UnifiProtectWebhookPlugin(PluginBase):
    """Receive UniFi Protect Alarm Manager webhooks and surface them on the board."""

    @property
    def plugin_id(self) -> str:
        return "unifi_protect_webhook"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # In-memory store of the most recent alarm (survives until process restart)
        self._last: Dict[str, Any] = {
            "alarm_name": "",
            "trigger_key": "",
            "device": "",
            "source": "",
            "timestamp": "",
            "message": "",
            "last_received": "",
        }

    # ------------------------------------------------------------------
    # Data for templates
    # ------------------------------------------------------------------

    def fetch_data(self) -> PluginResult:
        """Return the last received alarm (if any) as template variables."""
        return PluginResult(available=True, data=dict(self._last))

    # ------------------------------------------------------------------
    # Webhook entry point
    # ------------------------------------------------------------------

    def receive_payload(
        self,
        payload: Any,
        headers: Dict[str, str],
        raw_body: bytes = b"",
    ) -> None:
        """
        Called by FiestaBoard when a request hits the plugin webhook endpoint.

        UniFi Protect example POST body:
        {
          "alarm": {
            "name": "Motion at Front Door",
            "sources": [],
            "conditions": [{"condition": {"type": "is", "source": "motion"}}],
            "triggers": [{"key": "motion", "device": "74ACB99F4E24"}]
          },
          "timestamp": 1722526793954
        }
        """
        self._check_auth(headers)

        alarm_name, trigger_key, device, source, ts = self._parse_payload(payload)

        # Build display message from user template
        template = (self.config or {}).get("message_template") or "ALARM: {name}"
        message = (
            template.replace("{name}", alarm_name or "Protect Alarm")
            .replace("{key}", trigger_key or "")
            .replace("{device}", device or "")
            .replace("{source}", source or "")
        )
        # Fit the narrowest board (Note = 15 tiles). Flagship pages can still
        # use longer multi-line layouts via template variables if desired.
        max_w = 15
        message = message.upper().strip()[:max_w]

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        self._last = {
            "alarm_name": (alarm_name or "")[:max_w],
            "trigger_key": (trigger_key or "")[:max_w],
            "device": (device or "")[:max_w],
            "source": (source or "")[:max_w],
            "timestamp": (ts or "")[:max_w],
            "message": message,
            "last_received": now_iso[:max_w],
        }

        duration = int((self.config or {}).get("default_duration_seconds") or 120)
        priority_name = (self.config or {}).get("priority") or "urgent"
        priority = PRIORITY_MAP.get(priority_name, TriggerPriority.URGENT)

        trigger_id = f"unifi_protect_{ts or int(datetime.now(timezone.utc).timestamp())}"

        logger.info(
            "UniFi Protect webhook: name=%r key=%r device=%r → firing trigger %s",
            alarm_name,
            trigger_key,
            device,
            trigger_id,
        )

        self.fire_trigger(
            TriggerResult(
                triggered=True,
                trigger_id=trigger_id,
                message=message,
                priority=priority,
                duration_seconds=duration,
                data={
                    "alarm_name": self._last["alarm_name"],
                    "trigger_key": self._last["trigger_key"],
                    "device": self._last["device"],
                    "source": self._last["source"],
                    "timestamp": self._last["timestamp"],
                },
            )
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _check_auth(self, headers: Dict[str, str]) -> None:
        """Shared-secret check. Raises PermissionError → 403 when configured.

        Accepted sources (first match wins):
          - Header: X-Webhook-Token: <token>
          - Header: X-Unifi-Token: <token>
          - Header: Authorization: Bearer <token>
        """
        secret = str((self.config or {}).get("secret_token") or "").strip()
        if not secret:
            # No token configured → open endpoint (only safe on a private LAN)
            return

        lower = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
        provided = (
            lower.get("x-webhook-token")
            or lower.get("x-unifi-token")
            or ""
        )
        if not provided:
            auth = lower.get("authorization") or ""
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()

        # Constant-time compare to avoid timing side-channels
        if not provided or not hmac.compare_digest(provided, secret):
            logger.warning("UniFi Protect webhook: invalid or missing secret token")
            raise PermissionError("Invalid webhook token")

    def _parse_payload(self, payload: Any) -> tuple[str, str, str, str, str]:
        """
        Extract useful fields from UniFi Protect webhook body.
        Tolerates missing keys and both POST JSON and simple GET-style payloads.
        """
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            # Some gateways send the body as a string
            return str(payload)[:40], "", "", "", ""

        alarm = payload.get("alarm") or {}
        if not isinstance(alarm, dict):
            alarm = {}

        name = str(alarm.get("name") or payload.get("name") or "Protect Alarm")

        # First trigger entry (most common case)
        triggers = alarm.get("triggers") or []
        trigger_key = ""
        device = ""
        if triggers and isinstance(triggers, list) and isinstance(triggers[0], dict):
            trigger_key = str(triggers[0].get("key") or "")
            device = str(triggers[0].get("device") or "")

        # Condition source (e.g. "motion")
        source = ""
        conditions = alarm.get("conditions") or []
        if conditions and isinstance(conditions, list):
            first = conditions[0]
            if isinstance(first, dict):
                cond = first.get("condition") or first
                if isinstance(cond, dict):
                    source = str(cond.get("source") or cond.get("type") or "")

        # Timestamp (ms epoch → readable)
        ts_raw = payload.get("timestamp")
        ts = ""
        if ts_raw is not None:
            try:
                ms = int(ts_raw)
                ts = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).strftime(
                    "%Y-%m-%d %H:%M:%S UTC"
                )
            except (TypeError, ValueError, OSError):
                ts = str(ts_raw)

        return name, trigger_key, device, source, ts

    def validate_config(self, config: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        duration = config.get("default_duration_seconds")
        if duration is not None:
            try:
                d = int(duration)
                if d < 15 or d > 3600:
                    errors.append("default_duration_seconds must be between 15 and 3600")
            except (TypeError, ValueError):
                errors.append("default_duration_seconds must be an integer")
        priority = config.get("priority")
        if priority is not None and priority not in PRIORITY_MAP:
            errors.append("priority must be one of: normal, high, urgent")
        return errors
