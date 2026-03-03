# Troubleshooting Matrix

Use this matrix when preflight or post-link checks fail.

| Check ID | Symptom | Likely Cause | Fix | Re-test |
| --- | --- | --- | --- | --- |
| `meta_token_present` | Missing token error | Token not passed at runtime | Export `META_ACCESS_TOKEN` or pass `--meta-token` | Re-run the same command |
| `app_access` | Cannot access app | Wrong `META_APP_ID` or missing permissions | Verify app ID and token scope for your Tech Provider app | Re-run `meta_preflight.py` |
| `waba_access` | Cannot access WABA | WABA not shared or ID mismatch | Confirm business asset access and correct `WABA_ID` | Re-run `meta_preflight.py` |
| `phone_access` | Cannot access phone | Wrong `PHONE_NUMBER_ID` or incomplete signup | Re-check selected number in Embedded Signup and copy the correct ID | Re-run failing command |
| `phone_in_waba` | Number not listed under WABA | Number linked to a different WABA | Repeat Embedded Signup and pick the intended WABA and number | Re-run `meta_preflight.py` |
| `webhook_url_format` | URL format invalid | Missing scheme or host | Use full URL, prefer `https://host/path` | Re-run `post_link_check.py` |
| `webhook_reachability` | Endpoint unreachable or 5xx | Route not public, TLS invalid, service down | Expose endpoint publicly, fix TLS, restart OpenClaw service | Re-run `post_link_check.py` |

## Deterministic Recovery Sequence
1. Fix the first failing check in the output.
2. Re-run the same command.
3. Move to the next failure only after the first one returns `ok`.
4. When all checks are `ok`, run an inbound message test.

## Useful Commands
Preflight:
```bash
python3 scripts/meta_preflight.py \
  --app-id "$META_APP_ID" \
  --waba-id "$WABA_ID" \
  --phone-number-id "$PHONE_NUMBER_ID"
```

Post-link:
```bash
python3 scripts/post_link_check.py \
  --phone-number-id "$PHONE_NUMBER_ID" \
  --openclaw-webhook-url "$OPENCLAW_WEBHOOK_URL"
```
