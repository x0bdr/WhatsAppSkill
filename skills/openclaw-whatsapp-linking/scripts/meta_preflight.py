#!/usr/bin/env python3
"""Validate Meta assets before Embedded Signup and OpenClaw linking."""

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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run preflight checks for Meta Tech Provider onboarding."
    )
    parser.add_argument(
        "--meta-token",
        help="Meta access token. Falls back to META_ACCESS_TOKEN.",
    )
    parser.add_argument("--app-id", required=True, help="Meta app ID.")
    parser.add_argument("--waba-id", required=True, help="WhatsApp Business Account ID.")
    parser.add_argument(
        "--phone-number-id",
        required=True,
        help="WhatsApp phone number ID to connect.",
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
    params: dict[str, str] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[bool, int | None, dict[str, Any]]:
    query: dict[str, str] = {}
    if params:
        query.update(params)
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
        append_step(next_steps, "Provide a valid Meta token and rerun preflight.")
    else:
        append_check(
            checks,
            "meta_token_present",
            True,
            "Meta token was provided through argument or environment.",
        )

        app_ok, _, app_payload = graph_get(
            args.app_id,
            token,
            args.graph_version,
            fields="id,name",
            timeout=args.timeout,
        )
        if app_ok:
            app_name = str(app_payload.get("name", "unknown app"))
            append_check(checks, "app_access", True, f"App is reachable: {app_name}.")
        else:
            append_check(
                checks,
                "app_access",
                False,
                f"Cannot access app {args.app_id}: {graph_error_message(app_payload, token)}",
            )
            append_step(
                next_steps,
                "Confirm META_APP_ID matches your Tech Provider app and token permissions.",
            )
            if graph_error_code(app_payload) == 190:
                append_step(next_steps, "Regenerate the Meta access token, then rerun preflight.")

        waba_ok, _, waba_payload = graph_get(
            args.waba_id,
            token,
            args.graph_version,
            fields="id,name",
            timeout=args.timeout,
        )
        if waba_ok:
            waba_name = str(waba_payload.get("name", "unknown WABA"))
            append_check(checks, "waba_access", True, f"WABA is reachable: {waba_name}.")
        else:
            append_check(
                checks,
                "waba_access",
                False,
                f"Cannot access WABA {args.waba_id}: {graph_error_message(waba_payload, token)}",
            )
            append_step(
                next_steps,
                "Verify the WABA ID and grant your app access to the customer business assets.",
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
                "Confirm PHONE_NUMBER_ID is correct and selected during Embedded Signup.",
            )

        membership_ok, _, membership_payload = graph_get(
            f"{args.waba_id}/phone_numbers",
            token,
            args.graph_version,
            fields="id,display_phone_number",
            params={"limit": "200"},
            timeout=args.timeout,
        )
        if membership_ok:
            numbers = membership_payload.get("data")
            if not isinstance(numbers, list):
                numbers = []

            found = False
            for item in numbers:
                if isinstance(item, dict) and str(item.get("id")) == args.phone_number_id:
                    found = True
                    break

            if found:
                append_check(
                    checks,
                    "phone_in_waba",
                    True,
                    "Phone number is attached to the provided WABA.",
                )
            else:
                append_check(
                    checks,
                    "phone_in_waba",
                    False,
                    "Phone number is not listed under the provided WABA.",
                )
                append_step(
                    next_steps,
                    "Redo Embedded Signup and choose the same WABA and phone number.",
                )
        else:
            append_check(
                checks,
                "phone_in_waba",
                False,
                (
                    f"Cannot list phone numbers for WABA {args.waba_id}: "
                    f"{graph_error_message(membership_payload, token)}"
                ),
            )
            append_step(
                next_steps,
                "Ensure your token can read WABA phone numbers, then rerun preflight.",
            )

    overall = "ok" if all(check["status"] == "ok" for check in checks) else "error"
    if overall == "ok":
        append_step(next_steps, "Proceed to Embedded Signup and OpenClaw webhook configuration.")

    result: dict[str, Any] = {
        "status": overall,
        "checks": checks,
        "next_steps": next_steps,
        "redacted_context": {
            "graph_version": args.graph_version,
            "app_id": args.app_id,
            "waba_id": args.waba_id,
            "phone_number_id": args.phone_number_id,
        },
    }

    if args.json_output:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print_human(result)

    return 0 if overall == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
