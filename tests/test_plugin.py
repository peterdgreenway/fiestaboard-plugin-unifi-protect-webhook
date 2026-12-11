"""Basic tests for UniFi Protect Webhook plugin."""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

# When running inside the full FiestaBoard tree, imports resolve against src.
# For a standalone external plugin these tests illustrate expected behaviour;
# run them from the FiestaBoard repo after placing the plugin under plugins/
# or external_plugins/.


SAMPLE_PAYLOAD = {
    "alarm": {
        "name": "test post",
        "sources": [],
        "conditions": [
            {"condition": {"type": "is", "source": "motion"}}
        ],
        "triggers": [
            {"key": "motion", "device": "74ACB99F4E24"}
        ],
    },
    "timestamp": 1722526793954,
}


def _make_plugin(config=None):
    """Instantiate the plugin with a minimal config (avoids full app bootstrap)."""
    from unifi_protect_webhook import UnifiProtectWebhookPlugin  # type: ignore

    plugin = UnifiProtectWebhookPlugin.__new__(UnifiProtectWebhookPlugin)
    plugin.config = config or {
        "default_duration_seconds": 120,
        "priority": "urgent",
        "message_template": "ALARM: {name}",
    }
    plugin._last = {
        "alarm_name": "",
        "trigger_key": "",
        "device": "",
        "source": "",
        "timestamp": "",
        "message": "",
        "last_received": "",
    }
    return plugin


def test_parse_payload_full():
    plugin = _make_plugin()
    name, key, device, source, ts = plugin._parse_payload(SAMPLE_PAYLOAD)
    assert name == "test post"
    assert key == "motion"
    assert device == "74ACB99F4E24"
    assert source == "motion"
    assert "2024" in ts or "UTC" in ts


def test_parse_payload_empty():
    plugin = _make_plugin()
    name, key, device, source, ts = plugin._parse_payload({})
    assert name == "Protect Alarm"
    assert key == ""
    assert device == ""


def test_auth_rejects_bad_token():
    plugin = _make_plugin({"secret_token": "s3cret"})
    with pytest.raises(PermissionError):
        plugin._check_auth({"X-Webhook-Token": "wrong"})


def test_auth_accepts_good_token():
    plugin = _make_plugin({"secret_token": "s3cret"})
    plugin._check_auth({"X-Webhook-Token": "s3cret"})  # should not raise


def test_auth_skips_when_no_secret():
    plugin = _make_plugin({})
    plugin._check_auth({})  # should not raise


def test_validate_config_ok():
    plugin = _make_plugin()
    assert plugin.validate_config({"default_duration_seconds": 60, "priority": "high"}) == []


def test_validate_config_bad_duration():
    plugin = _make_plugin()
    errs = plugin.validate_config({"default_duration_seconds": 5})
    assert any("duration" in e for e in errs)
