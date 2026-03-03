#!/usr/bin/env python3
"""Validate phone access and OpenClaw webhook reachability after linking."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_GRAPH_VERSION = "v21.0"
DEFAULT_TIMEOUT_SECONDS = 15
MAX_MESSAGE_LENGTH = 280
LOCAL_HTTP_HOSTS = {"localhost", "127.0.0.1", "::1"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run post-link checks for OpenClaw WhatsApp onboarding."
    )
    parser.add_argument(
        "--meta-token",
        help="Meta access token. Falls back to META_ACCESS_TOKEN.",
    )
    parser.add_argument(
        "--phone-number-id",
        required=True,
        help="WhatsApp phone number ID that should be connected.",
    )
    parser.add_argument(
        "--openclaw-webhook-url",
        required=True,
        help="Public OpenClaw webhook URL.",
    )
    parser.add_argument(
        "--graph-version",
        default=os.getenv("META_GRAPH_VERSION", DEFAULT_GRAPH_VERSION),
        help="Graph API version (default: META_GRAPH_VERSION or v21.0).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="HTTP timeout in seconds.",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    return parser.parse_args()


def shorten(text: str, limit: int = MAX_MESSAGE_LENGTH) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def redact(text: str, token: str) -> str:
    if not token:
        return text
    return text.replace(token, "[REDACTED]")


def parse_json_payload(raw_body: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_body)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {"error": {"message": shorten(raw_body or "Unknown response body.")}}


def graph_get(
    resource: str,
    token: str,
    graph_version: str,
    *,
    fields: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[bool, int | None, dict[str, Any]]:
    query: dict[str, str] = {}
    if fields:
        query["fields"] = fields

    url = f"https://graph.facebook.com/{graph_version}/{resource.lstrip('/')}"
    if query:
        url = f"{url}?{urllib.parse.urlencode(query)}"

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "openclaw-whatsapp-linking/1.0",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_body = response.read().decode("utf-8", errors="replace")
            payload = parse_json_payload(raw_body) if raw_body else {}
            return True, response.getcode(), payload
    except urllib.error.HTTPError as exc:
        raw_body = exc.read().decode("utf-8", errors="replace")
        payload = parse_json_payload(raw_body)
        return False, exc.code, payload
    except urllib.error.URLError as exc:
        message = shorten(str(getattr(exc, "reason", exc)))
        return False, None, {"error": {"message": message}}


def graph_error_message(payload: dict[str, Any], token: str) -> str:
    error = payload.get("error")
    if not isinstance(error, dict):
        return "Graph API request failed."

    message = str(error.get("message", "Graph API request failed."))
    message = redact(shorten(message), token)
    code = error.get("code")
    subcode = error.get("error_subcode")

    suffix_parts: list[str] = []
    if code is not None:
        suffix_parts.append(f"code={code}")
    if subcode is not None:
        suffix_parts.append(f"subcode={subcode}")

    if not suffix_parts:
        return message
    return f"{message} ({', '.join(suffix_parts)})"


def graph_error_code(payload: dict[str, Any]) -> int | None:
    error = payload.get("error")
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    if isinstance(code, int):
        return code
    return None


def sanitize_webhook_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def validate_webhook_url(url: str) -> tuple[bool, str]:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in {"https", "http"}:
        return False, "Webhook URL must use https (or http for localhost testing)."
    if not parts.netloc:
        return False, "Webhook URL must include a host."

    hostname = (parts.hostname or "").lower()
    if parts.scheme != "https" and hostname not in LOCAL_HTTP_HOSTS:
        return False, "Webhook URL must use https for non-localhost endpoints."

    return True, "Webhook URL format is valid."


def probe_webhook(url: str, timeout: int) -> tuple[bool, str]:
    parts = urllib.parse.urlsplit(url)
    existing_query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    probe_query = existing_query + [
        ("hub.mode", "subscribe"),
        ("hub.challenge", "codex-health-check"),
        ("hub.verify_token", "codex-health-check"),
    ]
    probe_url = urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(probe_query), parts.fragment)
    )

    request = urllib.request.Request(
        probe_url,
        headers={"User-Agent": "openclaw-whatsapp-linking/1.0"},
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            code = response.getcode()
            return True, f"Webhook endpoint responded to challenge probe with HTTP {code}."
    except urllib.error.HTTPError as exc:
        code = exc.code
        if code < 500:
            return (
                True,
                (
                    "Webhook endpoint is reachable but rejected challenge "
                    f"(HTTP {code}). Verify token handling in OpenClaw."
                ),
            )
        return False, f"Webhook endpoint returned server error HTTP {code}."
    except urllib.error.URLError as exc:
        reason = shorten(str(getattr(exc, "reason", exc)))
        return False, f"Webhook endpoint is not reachable: {reason}"


def append_check(checks: list[dict[str, str]], check_id: str, ok: bool, message: str) -> None:
    checks.append(
        {
            "id": check_id,
            "status": "ok" if ok else "error",
            "message": shorten(message),
        }
    )


def append_step(next_steps: list[str], step: str) -> None:
    if step not in next_steps:
        next_steps.append(step)


def print_human(result: dict[str, Any]) -> None:
    print(f"status: {result['status']}")
    for check in result["checks"]:
        prefix = "OK" if check["status"] == "ok" else "ERROR"
        print(f"[{prefix}] {check['id']}: {check['message']}")

    next_steps = result.get("next_steps") or []
    if next_steps:
        print("next_steps:")
        for index, step in enumerate(next_steps, start=1):
            print(f"{index}. {step}")


def main() -> int:
    args = parse_args()
    token = (args.meta_token or os.getenv("META_ACCESS_TOKEN", "")).strip()

    checks: list[dict[str, str]] = []
    next_steps: list[str] = []

    if not token:
        append_check(
            checks,
            "meta_token_present",
            False,
            "Missing Meta token. Pass --meta-token or set META_ACCESS_TOKEN.",
        )
        append_step(next_steps, "Provide a valid Meta token and rerun post-link checks.")
    else:
        append_check(
            checks,
            "meta_token_present",
            True,
            "Meta token was provided through argument or environment.",
        )

        phone_ok, _, phone_payload = graph_get(
            args.phone_number_id,
            token,
            args.graph_version,
            fields="id,display_phone_number,verified_name,quality_rating,status",
            timeout=args.timeout,
        )
        if phone_ok:
            display = str(phone_payload.get("display_phone_number", "unknown number"))
            append_check(checks, "phone_access", True, f"Phone number is reachable: {display}.")
        else:
            append_check(
                checks,
                "phone_access",
                False,
                (
                    f"Cannot access phone number {args.phone_number_id}: "
                    f"{graph_error_message(phone_payload, token)}"
                ),
            )
            append_step(
                next_steps,
                "Verify PHONE_NUMBER_ID and ensure the number is linked to your app.",
            )
            if graph_error_code(phone_payload) == 190:
                append_step(next_steps, "Regenerate the Meta access token, then rerun the check.")

    webhook_ok, webhook_message = validate_webhook_url(args.openclaw_webhook_url)
    append_check(checks, "webhook_url_format", webhook_ok, webhook_message)
    if not webhook_ok:
        append_step(next_steps, "Fix OPENCLAW_WEBHOOK_URL format before retrying.")

    if webhook_ok:
        probe_ok, probe_message = probe_webhook(args.openclaw_webhook_url, args.timeout)
        append_check(checks, "webhook_reachability", probe_ok, probe_message)
        if not probe_ok:
            append_step(
                next_steps,
                "Expose the OpenClaw webhook publicly with valid TLS, then rerun this check.",
            )

    overall = "ok" if all(check["status"] == "ok" for check in checks) else "error"
    if overall == "ok":
        append_step(
            next_steps,
            "Send a real WhatsApp message to confirm OpenClaw receives inbound events end-to-end.",
        )

    result: dict[str, Any] = {
        "status": overall,
        "checks": checks,
        "next_steps": next_steps,
        "redacted_context": {
            "graph_version": args.graph_version,
            "phone_number_id": args.phone_number_id,
            "openclaw_webhook_url": sanitize_webhook_url(args.openclaw_webhook_url),
        },
    }

    if args.json_output:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print_human(result)

    return 0 if overall == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
