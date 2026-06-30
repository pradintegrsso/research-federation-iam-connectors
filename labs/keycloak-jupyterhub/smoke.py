#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Smoke checks for RFIC-LAB-01.

The runtime checks use the synthetic Keycloak realm and JupyterHub config only.
They do not contact any real federation endpoint or production target service.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Mapping, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


LAB_ROOT = Path(__file__).resolve().parent
REPO_ROOT = LAB_ROOT.parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from research_federation_iam import (  # noqa: E402
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
)


def _json_response(url: str, *, token: Optional[str] = None, data: Optional[bytes] = None) -> Dict[str, Any]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = Request(url, data=data, headers=headers)
    with urlopen(request, timeout=10) as response:  # noqa: S310 - local lab URL only.
        return json.loads(response.read().decode("utf-8"))


def _http_status(url: str) -> int:
    try:
        with urlopen(url, timeout=10) as response:  # noqa: S310 - local lab URL only.
            return int(response.status)
    except HTTPError as exc:
        return int(exc.code)


def _wait_for_json(url: str, timeout_seconds: int) -> Dict[str, Any]:
    deadline = time.time() + timeout_seconds
    last_error: Optional[str] = None
    while time.time() < deadline:
        try:
            return _json_response(url)
        except (OSError, URLError, HTTPError, json.JSONDecodeError) as exc:
            last_error = str(exc)
            time.sleep(2)
    raise RuntimeError(f"timed out waiting for {url}: {last_error}")


def _token_for_user(
    *,
    keycloak_url: str,
    client_id: str,
    client_secret: str,
    username: str,
    password: str,
) -> Dict[str, Any]:
    payload = urlencode(
        {
            "grant_type": "password",
            "client_id": client_id,
            "client_secret": client_secret,
            "username": username,
            "password": password,
            "scope": "openid profile email",
        }
    ).encode("utf-8")
    return _json_response(
        f"{keycloak_url}/realms/rfic-lab/protocol/openid-connect/token",
        data=payload,
    )


def _userinfo(*, keycloak_url: str, access_token: str) -> Dict[str, Any]:
    return _json_response(
        f"{keycloak_url}/realms/rfic-lab/protocol/openid-connect/userinfo",
        token=access_token,
    )


def _check_user(
    *,
    keycloak_url: str,
    client_id: str,
    client_secret: str,
    username: str,
    expect_groups: List[str],
    expect_subject: bool = True,
) -> Dict[str, Any]:
    token = _token_for_user(
        keycloak_url=keycloak_url,
        client_id=client_id,
        client_secret=client_secret,
        username=username,
        password="change-me-local-only",
    )
    info = _userinfo(keycloak_url=keycloak_url, access_token=token["access_token"])
    try:
        claims = normalize_claims(info, required_subject_claims=("voperson_id",))
        groups = sorted(
            {
                entitlement_to_group_name(entitlement, separator="/")
                for entitlement in claims.entitlements
            }
        )
        subject_ok = bool(claims.subject_key)
        fail_closed = False
    except MissingRequiredClaim:
        groups = []
        subject_ok = False
        fail_closed = True

    return {
        "username": username,
        "subject_present": subject_ok,
        "fail_closed": fail_closed,
        "groups": groups,
        "expected_groups": expect_groups,
        "groups_match": groups == expect_groups,
        "required_subject_claim": "voperson_id",
        "userinfo_claim_keys": sorted(info.keys()),
        "raw_values_redacted": True,
    }


def _self_test() -> Dict[str, Any]:
    realm_path = LAB_ROOT / "keycloak" / "realm-export.json"
    config_path = LAB_ROOT / "jupyterhub" / "jupyterhub_config.py"
    realm = json.loads(realm_path.read_text(encoding="utf-8"))
    config = config_path.read_text(encoding="utf-8")
    client = next(client for client in realm["clients"] if client["clientId"] == "jupyterhub-rfic")
    users = {user["username"]: user for user in realm["users"]}
    return {
        "realm_name": realm["realm"],
        "client_present": client["clientId"] == "jupyterhub-rfic",
        "direct_access_grants_enabled": client["directAccessGrantsEnabled"] is True,
        "user_count": len(users),
        "personas_present": all(
            name in users
            for name in [
                "alice-researcher",
                "bob-admin",
                "carol-expired",
                "dave-no-entitlement",
                "eve-missing-subject",
            ]
        ),
        "jupyterhub_manage_groups": "manage_groups = True" in config,
        "jupyterhub_no_allow_all_shortcut": "allow_all = True" not in config,
        "jupyterhub_auth_state_groups_key": "auth_state_groups_key = lab_groups_from_auth_state" in config,
    }


def run(args: argparse.Namespace) -> Dict[str, Any]:
    self_test = _self_test()
    if args.self_test:
        return {
            "schema": "RFIC_LAB_01_SMOKE_RESULT_V1",
            "mode": "self_test",
            "ok": all(self_test.values()),
            "checks": self_test,
        }

    discovery = _wait_for_json(
        f"{args.keycloak_url}/realms/rfic-lab/.well-known/openid-configuration",
        timeout_seconds=args.timeout,
    )
    users = [
        _check_user(
            keycloak_url=args.keycloak_url,
            client_id=args.client_id,
            client_secret=args.client_secret,
            username="alice-researcher",
            expect_groups=["project/team"],
        ),
        _check_user(
            keycloak_url=args.keycloak_url,
            client_id=args.client_id,
            client_secret=args.client_secret,
            username="bob-admin",
            expect_groups=["project_admin"],
        ),
        _check_user(
            keycloak_url=args.keycloak_url,
            client_id=args.client_id,
            client_secret=args.client_secret,
            username="dave-no-entitlement",
            expect_groups=[],
        ),
        _check_user(
            keycloak_url=args.keycloak_url,
            client_id=args.client_id,
            client_secret=args.client_secret,
            username="eve-missing-subject",
            expect_groups=[],
            expect_subject=False,
        ),
    ]
    jupyter_status = _http_status(f"{args.jupyterhub_url}/hub/login")
    ok = (
        bool(discovery.get("issuer"))
        and all(user["groups_match"] for user in users)
        and users[-1]["fail_closed"] is True
        and jupyter_status in {200, 302, 403}
    )
    return {
        "schema": "RFIC_LAB_01_SMOKE_RESULT_V1",
        "mode": "runtime",
        "ok": ok,
        "proof_state": "local_runtime_tested" if ok else "runtime_attempt_failed",
        "keycloak": {
            "issuer": discovery.get("issuer"),
            "token_endpoint_present": bool(discovery.get("token_endpoint")),
            "userinfo_endpoint_present": bool(discovery.get("userinfo_endpoint")),
        },
        "jupyterhub": {
            "login_status": jupyter_status,
            "login_path_ready": jupyter_status in {200, 302, 403},
        },
        "users": users,
        "non_claims": [
            "no production IdP",
            "no real federation",
            "no production JupyterHub",
            "no notebook data",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("--self-test", action="store_true", help="Validate local files only")
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--keycloak-url", default=os.environ.get("RFIC_KEYCLOAK_URL", "http://localhost:8080"))
    parser.add_argument("--jupyterhub-url", default=os.environ.get("RFIC_JUPYTERHUB_URL", "http://localhost:8000"))
    parser.add_argument("--client-id", default=os.environ.get("RFIC_JUPYTERHUB_CLIENT_ID", "jupyterhub-rfic"))
    parser.add_argument(
        "--client-secret",
        default=os.environ.get("RFIC_JUPYTERHUB_CLIENT_SECRET", "rfic-local-dev-secret"),
    )
    args = parser.parse_args()

    result = run(args)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print("ok={ok} mode={mode}".format(**result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
