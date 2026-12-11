# UniFi Protect Webhook – Setup Guide

## 1. Install the plugin

**From a git repository**

```bash
curl -X POST http://YOUR_FIESTABOARD_HOST:4420/api/plugins/install \
  -H "Content-Type: application/json" \
  -d '{"repository": "https://github.com/peterdgreenway/fiestaboard-plugin--unifi-protect-webhook"}'
```

Or copy the plugin folder into FiestaBoard’s `external_plugins/` directory and restart.

## 2. Generate a secret token

You need a long, random string that only FiestaBoard and UniFi Protect know.

**Option A – terminal (recommended)**

```bash
# 32 random bytes as URL-safe text (~43 characters)
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# or with openssl
openssl rand -base64 32
```

**Option B – password manager**  
Create a random password of 32+ characters (letters, numbers, symbols fine).

**Option C – online**  
Only if you trust the site; prefer local generation.

Copy the token somewhere safe. You will paste it in **two** places: FiestaBoard and UniFi Protect.

Example token (do **not** reuse this one):

```
xK9mP2vR7nQ4wL8jT5hF1sA6bC3dE0gH-yU2iO9pZ
```

## 3. Configure the plugin in FiestaBoard

1. Open FiestaBoard → **Integrations**.
2. Enable **UniFi Protect Webhook**.
3. Open its settings.
4. Paste the token into **Webhook Secret Token**.
5. Set **Default display duration** (e.g. `120`) and **Priority** (`urgent` is typical for alarms).
6. Optionally edit **Message template** (placeholders: `{name}`, `{key}`, `{device}`, `{source}`).
7. Save.

When a token is set, every request without the matching header is rejected with **403**.

## 4. Point UniFi Protect at FiestaBoard

1. UniFi Protect → **Alarm Manager** → edit or create an alarm.
2. Under **Action**, choose **Webhook** → **Custom Webhook**.
3. Fill in:

| Field | Value |
| --- | --- |
| **Delivery URL** | `http://YOUR_FIESTABOARD_HOST:4420/api/plugins/unifi_protect_webhook/webhook` |
| **Delivery method** | **POST** |
| **Authentication** | **None** (token is sent as a custom header instead) |
| **Default Content** | Selected |
| **Use Thumbnails** | Off |

4. Click **Add Header** (or equivalent advanced headers UI):

| Header name | Header value |
| --- | --- |
| `X-Webhook-Token` | *(exact same token you put in FiestaBoard)* |

5. Save the alarm.

If Protect’s UI only supports a single “Authentication” dropdown and no custom headers, check for an advanced / custom headers section. The plugin also accepts:

- `X-Unifi-Token: <token>`
- `Authorization: Bearer <token>`

## 5. Test

With the token configured:

```bash
curl -X POST "http://YOUR_FIESTABOARD_HOST:4420/api/plugins/unifi_protect_webhook/webhook" \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Token: YOUR_SECRET_TOKEN_HERE" \
  -d '{
    "alarm": {
      "name": "Test Motion",
      "conditions": [{"condition": {"type": "is", "source": "motion"}}],
      "triggers": [{"key": "motion", "device": "AABBCCDDEEFF"}]
    },
    "timestamp": 1722526793954
  }'
```

- **200 / success** and board updates → token and URL are correct.
- **403** → token missing or does not match.
- **404** → wrong path or plugin not installed/enabled; try alternate paths documented in the plugin README.

## Network notes

- Protect (UniFi OS / NVR) must be able to reach FiestaBoard on the chosen host and port.
- Prefer a private LAN URL. If the endpoint is reachable from the internet, **always** set a strong token.
- Leaving **Webhook Secret Token** empty disables auth (any POST is accepted). Only do this on a closed network.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| 403 | Token mismatch, wrong header name, or trailing spaces |
| 404 | Plugin not installed/enabled, or incorrect webhook path |
| 400 | Body not valid JSON; use POST |
| Board never changes | Plugin disabled, no trigger page, priority too low, or duration expired |
| Empty name on board | Set a clear alarm name in Protect Alarm Manager |
