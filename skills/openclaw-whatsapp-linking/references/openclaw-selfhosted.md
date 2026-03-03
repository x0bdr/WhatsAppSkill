# OpenClaw Self-Hosted Setup

Use this guide after Meta Embedded Signup completes.

## Configuration Model
- Keep one phone number per OpenClaw workspace for this version.
- Keep one webhook URL per workspace for deterministic routing.

## Required Runtime Values
- `OPENCLAW_WEBHOOK_URL`
- `PHONE_NUMBER_ID`
- `META_ACCESS_TOKEN` (runtime only)
- `META_GRAPH_VERSION` (optional, default `v21.0`)

## Workspace Configuration Steps
1. Open the target OpenClaw workspace configuration.
2. Set the WhatsApp provider mode to Meta Cloud API.
3. Set the connected `PHONE_NUMBER_ID`.
4. Set `OPENCLAW_WEBHOOK_URL` to the public callback URL.
5. Save and reload the workspace service.

## Post-Link Validation
Run the post-link check script:
```bash
python3 scripts/post_link_check.py \
  --phone-number-id "$PHONE_NUMBER_ID" \
  --openclaw-webhook-url "$OPENCLAW_WEBHOOK_URL"
```

Expected result:
- `status: ok`
- `phone_access` is `ok`
- `webhook_url_format` is `ok`
- `webhook_reachability` is `ok`

## Final Verification
1. Send a real inbound WhatsApp message.
2. Confirm OpenClaw receives and logs the event.
3. Confirm the message appears in the correct workspace session.
