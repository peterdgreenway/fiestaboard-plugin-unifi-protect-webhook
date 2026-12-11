# UniFi Protect Webhook Plugin

Receive UniFi Protect Alarm Manager webhooks and display the alarm on your Vestaboard (Note or Flagship) via FiestaBoard.

**→ [Setup Guide](./docs/SETUP.md)**

## Overview

When an alarm fires in UniFi Protect, Alarm Manager can POST (or GET) a webhook to FiestaBoard. This plugin parses the official Protect payload, stores the latest alarm as template variables, and immediately fires a high-priority trigger so the board shows the alarm message without waiting for the next poll cycle.

## Template Variables

| Variable | Description | Example |
| --- | --- | --- |
| `unifi_protect_webhook.alarm_name` | Alarm name from Protect | Motion at Front Door |
| `unifi_protect_webhook.trigger_key` | Trigger key (e.g. motion) | motion |
| `unifi_protect_webhook.device` | Device MAC / ID | 74ACB99F4E24 |
| `unifi_protect_webhook.source` | Condition source | motion |
| `unifi_protect_webhook.timestamp` | Alarm time (UTC) | 2024-08-01 12:59:53 UTC |
| `unifi_protect_webhook.message` | Formatted message (from template) | ALARM: MOTION AT FRONT DOOR |
| `unifi_protect_webhook.last_received` | When FiestaBoard received it | 2024-08-01 12:59:54 UTC |

## Example Templates

### Note (15×3)

```
{63}  ALARM
{{unifi_protect_webhook.alarm_name}}
{{unifi_protect_webhook.device}}
```

### Flagship (22×6)

```
{63}  UNIFI PROTECT ALARM
                      
{{unifi_protect_webhook.message}}
Device: {{unifi_protect_webhook.device}}
                      
{{unifi_protect_webhook.timestamp}}
```

## Configuration

| Setting | Type | Default | Description |
| --- | --- | --- | --- |
| `secret_token` | string | (empty) | Shared secret. When set, requests must send it as `X-Webhook-Token` (or `X-Unifi-Token` / `Authorization: Bearer …`). Generate with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`. Leave empty only on a private LAN. |
| `default_duration_seconds` | integer | 120 | How long the triggered page stays on the board |
| `priority` | enum | urgent | `normal`, `high`, or `urgent` |
| `message_template` | string | `ALARM: {name}` | Placeholders: `{name}`, `{key}`, `{device}`, `{source}` |

## Features

- Parses official UniFi Protect Alarm Manager POST body
- Shared-secret token auth (`X-Webhook-Token` header; constant-time compare)
- Immediate trigger (no polling delay)
- Last alarm available as template variables for scheduled pages
- Works with Vestaboard Note and Flagship

## Webhook URL

After enabling the plugin, FiestaBoard exposes a webhook endpoint of the form:

```
POST /api/plugins/unifi_protect_webhook/webhook
```

(Exact path may vary by FiestaBoard version; check the Integrations page or API docs for the live URL, including any base path or token query parameter your deployment uses.)

Point UniFi Protect → Alarm Manager → Action → Webhook → Custom Webhook at that URL. Prefer **HTTP POST** so the full alarm JSON is delivered.

## Payload Reference

UniFi Protect example (from Ubiquiti docs):

```json
{
  "alarm": {
    "name": "test post",
    "sources": [],
    "conditions": [
      {
        "condition": {
          "type": "is",
          "source": "motion"
        }
      }
    ],
    "triggers": [
      {
        "key": "motion",
        "device": "74ACB99F4E24"
      }
    ]
  },
  "timestamp": 1722526793954
}
```

## Architecture

- Inherits from `PluginBase`
- Implements `receive_payload` + `fire_trigger` (push pattern)
- Keeps last alarm in memory for `fetch_data()`
- No external API keys required
