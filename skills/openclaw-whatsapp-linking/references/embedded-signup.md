# Embedded Signup Runbook

Use this runbook when onboarding a customer-owned business number through Facebook Login and Meta Embedded Signup.

## Prerequisites
- Confirm your Meta app is configured for WhatsApp Embedded Signup.
- Confirm the customer has admin access to the target Business Manager.
- Confirm you can collect `META_APP_ID`, `WABA_ID`, and `PHONE_NUMBER_ID` after signup.
- Confirm `META_ACCESS_TOKEN` is available only at runtime.

## Step-by-Step Flow
1. Ask the customer to start Facebook Login from your onboarding entry point.
2. Ask the customer to choose their business in Embedded Signup.
3. Ask the customer to select the WhatsApp Business Account and phone number to connect.
4. Capture the resulting IDs from the callback or follow-up API calls:
- `WABA_ID`
- `PHONE_NUMBER_ID`
5. Run preflight before continuing:
```bash
python3 scripts/meta_preflight.py \
  --app-id "$META_APP_ID" \
  --waba-id "$WABA_ID" \
  --phone-number-id "$PHONE_NUMBER_ID"
```
6. If preflight fails, stop and resolve with `references/troubleshooting.md`.
7. If preflight passes, continue to OpenClaw webhook configuration.

## Success Criteria
- App access check is `ok`.
- WABA access check is `ok`.
- Phone access check is `ok`.
- Phone ownership in WABA check is `ok`.

## Handoff to OpenClaw
After Embedded Signup succeeds, continue with `references/openclaw-selfhosted.md` to complete webhook setup and post-link validation.
