#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Smoke checks for RFIC-LAB-05 (reusable reverse-proxy identity headers).

`--self-test` validates the lab assets + the helper behaviour (no Docker) and is
what the deterministic suite calls. Runtime mode drives the real gateway + echo:

  * a request authenticated as a synthetic persona, carrying SPOOFED inbound
    identity headers, reaches the echo upstream with the trusted RFIC headers and
    none of the spoofed values (anti-spoof + deterministic mapping + group
    derivation);
  * a request for a persona with no durable subject is rejected by the gateway
    (fail closed);
  * the trusted header set carries no password, token, or cookie.

No production claims, no real IdP/user/service data. The upstream is a neutral
echo app; the lab proves the pattern, not any specific product.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LAB_ROOT = Path(__file__).resolve().parent
REPO_ROOT = LAB_ROOT.parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from research_federation_iam import (  # noqa: E402
    MissingRequiredClaim,
    ProxyIdentityConfig,
    build_identity_headers,
    managed_header_names,
    strip_spoofed_identity_headers,
)

CONFIG = ProxyIdentityConfig()


def _request(url: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str]]:
    try:
        with urlopen(Request(url, headers=headers), timeout=15) as r:  # noqa: S310 - local lab.
            payload = json.loads(r.read().decode("utf-8", "replace"))
        received = payload.get("received_headers", {})
        # Normalize to a case-insensitive lookup.
        return r.status, {k.lower(): v for k, v in received.items()}
    except HTTPError as e:
        return e.code, {}


def _wait(url: str, timeout_seconds: int) -> None:
    deadline = time.time() + timeout_seconds
    last = None
    while time.time() < deadline:
        try:
            urlopen(Request(url, headers={"X-Lab-Persona": "alice"}), timeout=5)
            return
        except HTTPError:
            return  # any HTTP response means the gateway is serving
        except (OSError, URLError) as e:
            last = str(e)
            time.sleep(2)
    raise RuntimeError(f"gateway not ready: {url}: {last}")


def run_runtime(args: argparse.Namespace) -> Dict[str, Any]:
    gw = args.gateway_url.rstrip("/")
    _wait(gw + "/", args.timeout)
    steps: Dict[str, Any] = {}

    # Authenticated as alice, but the client SPOOFS identity headers.
    spoof = {
        "X-Lab-Persona": "alice",
        "X-Rfic-User": "attacker@evil.example",
        "X-Rfic-Groups": "fed-admins",
        "X-Rfic-Email": "attacker@evil.example",
        "X-Forwarded-For": "203.0.113.7",
    }
    status, echoed = _request(gw + "/", spoof)
    steps["status"] = status
    steps["stable_user_is_durable_subject"] = echoed.get("x-rfic-user") == "alice@login.example.org"
    steps["spoofed_user_stripped"] = echoed.get("x-rfic-user") != "attacker@evil.example"
    steps["spoofed_groups_stripped"] = echoed.get("x-rfic-groups") != "fed-admins"
    steps["group_from_entitlement"] = echoed.get("x-rfic-groups") == "project-team"
    steps["email_mapped"] = echoed.get("x-rfic-email") == "alice@example.org"
    steps["display_name_mapped"] = echoed.get("x-rfic-display-name") == "Alice Researcher"
    steps["entitlements_mapped"] = "group:project:team" in echoed.get("x-rfic-entitlements", "")
    steps["legitimate_header_survives"] = echoed.get("x-forwarded-for") == "203.0.113.7"
    steps["no_spoofed_attacker_value"] = "attacker@evil.example" not in json.dumps(echoed)

    # No-secret-material: none of the RFIC identity headers carry secrets.
    blob = json.dumps({k: v for k, v in echoed.items() if k.startswith("x-rfic-")}).lower()
    steps["no_secret_material"] = not any(
        s in blob for s in ("password", "token", "secret", "cookie", "authorization")
    )

    # Fail-closed: a persona with no durable subject is rejected.
    ghost_status, _ = _request(gw + "/", {"X-Lab-Persona": "ghost"})
    steps["missing_subject_fails_closed"] = ghost_status == 403

    ok = all(
        steps[k] is True
        for k in (
            "stable_user_is_durable_subject",
            "spoofed_user_stripped",
            "spoofed_groups_stripped",
            "group_from_entitlement",
            "email_mapped",
            "display_name_mapped",
            "entitlements_mapped",
            "legitimate_header_survives",
            "no_spoofed_attacker_value",
            "no_secret_material",
            "missing_subject_fails_closed",
        )
    )
    return {
        "schema": "RFIC_LAB_05_SMOKE_RESULT_V1",
        "mode": "runtime",
        "ok": ok,
        "proof_state": "local_runtime_tested" if ok else "runtime_attempt_failed",
        "steps": steps,
        "non_claims": [
            "no production support for any product",
            "no Posit/Shiny/Jupyter compatibility claimed (neutral echo upstream)",
            "no real IdP, tenant, institution, user, or service data",
            "no password/token/cookie persisted by RFIC",
        ],
    }


def _self_test() -> Dict[str, Any]:
    compose = (LAB_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    alice = {
        "voperson_id": "alice@login.example.org",
        "email": "alice@example.org",
        "name": "Alice Researcher",
        "eduperson_entitlement": ["urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"],
    }
    headers = build_identity_headers(alice, CONFIG)
    cleaned = strip_spoofed_identity_headers({"X-Rfic-User": "x", "Accept": "y"}, CONFIG)
    fail_closed = False
    try:
        build_identity_headers({"email": "z@example.org"}, CONFIG)
    except MissingRequiredClaim:
        fail_closed = True
    return {
        "compose_has_gateway_and_echo": "gateway" in compose and "echo" in compose,
        # Neutral upstream: both services build locally; no product image is
        # pulled. Product names appear only in disclaimer prose, not as images.
        "neutral_upstream_built_not_product_image": "echo" in compose and "image:" not in compose,
        "durable_subject_is_user_header": headers["X-Rfic-User"] == "alice@login.example.org",
        "group_derived": headers.get("X-Rfic-Groups") == "project-team",
        "spoof_stripped": "X-Rfic-User" not in cleaned and cleaned.get("Accept") == "y",
        "fail_closed_on_missing_subject": fail_closed,
        "no_secret_headers": set(headers) <= set(managed_header_names(CONFIG)),
    }


def run(args: argparse.Namespace) -> Dict[str, Any]:
    if args.self_test:
        checks = _self_test()
        return {
            "schema": "RFIC_LAB_05_SMOKE_RESULT_V1",
            "mode": "self_test",
            "ok": all(checks.values()),
            "checks": checks,
        }
    return run_runtime(args)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--gateway-url", default=os.environ.get("RFIC_GATEWAY_URL", "http://localhost:8089"))
    args = parser.parse_args()
    result = run(args)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print("ok={ok} mode={mode}".format(**result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
