---
name: openclaw-whatsapp-linking
description: Guide OpenClaw users through Meta WhatsApp Cloud API onboarding with Facebook Login (Embedded Signup) so they can connect their own business numbers through your Meta app as Tech Provider. Use when requests mention connecting a business number, Facebook login for WhatsApp onboarding, OpenClaw WhatsApp setup, webhook verification, or troubleshooting number-linking failures.
---

# OpenClaw WhatsApp Linking

## Overview
Onboard one customer-owned WhatsApp Business number per OpenClaw workspace through your Meta app as Tech Provider.
Run preflight checks before Embedded Signup and run post-link checks before marking onboarding complete.

## Required Inputs
Collect these values before starting onboarding:
- `META_ACCESS_TOKEN` (runtime only; never persist)
- `META_APP_ID`
- `WABA_ID`
- `PHONE_NUMBER_ID`
- `OPENCLAW_WEBHOOK_URL`
- `META_GRAPH_VERSION` (optional, defaults to `v21.0`)

## Workflow
1. Run `scripts/meta_preflight.py` before any onboarding action.
2. Guide Embedded Signup and asset selection using [references/embedded-signup.md](references/embedded-signup.md).
3. Configure OpenClaw self-hosted webhook settings using [references/openclaw-selfhosted.md](references/openclaw-selfhosted.md).
4. Run `scripts/post_link_check.py` after linking completes.
5. If checks fail, follow [references/troubleshooting.md](references/troubleshooting.md) and rerun the failed command.
6. Use Arabic prompts from [references/ar-guidance.md](references/ar-guidance.md) when Arabic user-facing text is needed.

## Commands
Export runtime secrets:
```bash
export META_ACCESS_TOKEN='...'
export META_GRAPH_VERSION='v21.0'
```

Run preflight:
```bash
python3 scripts/meta_preflight.py \
  --app-id "$META_APP_ID" \
  --waba-id "$WABA_ID" \
  --phone-number-id "$PHONE_NUMBER_ID"
```

Run post-link checks:
```bash
python3 scripts/post_link_check.py \
  --phone-number-id "$PHONE_NUMBER_ID" \
  --openclaw-webhook-url "$OPENCLAW_WEBHOOK_URL"
```

## Response Rules
- Keep technical instructions in English.
- Reuse Arabic operator or end-user prompts from `references/ar-guidance.md`.
- Never print, store, or commit tokens.
- Keep one phone number per OpenClaw workspace in this version.
- Keep billing, legal, and compliance workflows out of scope.
