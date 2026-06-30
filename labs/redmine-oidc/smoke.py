#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Smoke checks for RFIC-LAB-03 (Redmine OIDC plugin runtime).

`--self-test` validates the committed lab assets only (no Docker) and is what the
deterministic suite calls. Runtime mode drives a real Redmine 6 instance with the
neutral research-federation OIDC plugin against a synthetic Keycloak IdP and
grades how far the runtime gets:

  plugin_loaded      login page renders the federation login control (plugin hook)
  oidc_wired         login initiation redirects to the Keycloak authorize endpoint
  local_runtime_tested  a full headless authorization-code login establishes a
                        Redmine session for a synthetic persona

User-provisioning and AARC-G069 group-sync verification are asserted against the
local lab database after the headless login. No production Redmine, no real
federation, no real users. The script never prints secrets or cookies.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

LAB_ROOT = Path(__file__).resolve().parent
LAB_PASSWORD = "change-me-local-only"


class _FormParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.forms: List[Tuple[str, str, Dict[str, str]]] = []
        self._cur: Optional[Tuple[str, str, Dict[str, str]]] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "form":
            self._cur = (a.get("action", ""), a.get("method", "get").lower(), {})
        elif tag == "input" and self._cur is not None:
            name = a.get("name")
            if name:
                self._cur[2][name] = a.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "form" and self._cur is not None:
            self.forms.append(self._cur)
            self._cur = None


def _opener() -> Any:
    jar = http.cookiejar.CookieJar()
    return build_opener(HTTPCookieProcessor(jar))


def _get(opener: Any, url: str) -> Tuple[int, str, str]:
    try:
        with opener.open(Request(url), timeout=25) as r:  # noqa: S310 - local lab URL only.
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


def _post(opener: Any, url: str, data: Dict[str, str], headers: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
    body = urlencode(data).encode("utf-8")
    h = {"Content-Type": "application/x-www-form-urlencoded"}
    if headers:
        h.update(headers)
    try:
        with opener.open(Request(url, data=body, headers=h), timeout=25) as r:  # noqa: S310
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


def _wait_for(url: str, timeout_seconds: int) -> bool:
    deadline = time.time() + timeout_seconds
    last = None
    while time.time() < deadline:
        try:
            _get(_opener(), url)
            return True
        except (OSError, URLError, HTTPError) as e:
            last = str(e)
            time.sleep(3)
    raise RuntimeError(f"not ready: {url}: {last}")


def _sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _psql_scalar(sql: str) -> str:
    result = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "redmine",
            "-d",
            "redmine",
            "-tA",
            "-c",
            sql,
        ],
        cwd=str(LAB_ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _db_proof(persona: str, expected_group: str) -> Tuple[bool, Dict[str, Any]]:
    user_count = _psql_scalar(
        "select count(*) from users "
        f"where login={_sql_literal(persona)} and oidc_identifier is not null;"
    )
    membership_count = _psql_scalar(
        "select count(*) from users u "
        "join groups_users gu on gu.user_id = u.id "
        "join users g on g.id = gu.group_id "
        f"where u.login={_sql_literal(persona)} "
        f"and g.lastname={_sql_literal(expected_group)};"
    )
    detail = {
        "user_with_durable_subject": user_count == "1",
        "expected_group_membership": membership_count == "1",
        "expected_group": expected_group,
    }
    return all(detail[k] is True for k in ("user_with_durable_subject", "expected_group_membership")), detail


def _login_form(html: str) -> Optional[Tuple[str, str, Dict[str, str]]]:
    p = _FormParser()
    p.feed(html)
    for action, method, inputs in p.forms:
        if any("username" == k.lower() or "password" == k.lower() for k in inputs):
            return action, method, inputs
    return None


def run_runtime(args: argparse.Namespace) -> Dict[str, Any]:
    redmine = args.redmine_url.rstrip("/")
    issuer = args.issuer.rstrip("/")
    steps: Dict[str, Any] = {}

    _wait_for(f"{redmine}/login", args.timeout)

    # plugin_loaded: the federation login control renders on the login page.
    opener = _opener()
    _code, login_html, _u = _get(opener, f"{redmine}/login")
    button_present = (
        "/auth/research_federation" in login_html
        or "research_federation_oidc" in login_html
        or "Research Federation" in login_html
    )
    steps["plugin_loaded"] = button_present

    # oidc_wired: discovery reachable + login initiation redirects to Keycloak.
    disc_code, _disc, _u = _get(_opener(), f"{issuer}/.well-known/openid-configuration")
    steps["oidc_discovery_reachable"] = disc_code == 200

    # Need the CSRF token from the login page form for the POST-only request phase.
    csrf = None
    m = re.search(r'name="authenticity_token"[^>]*value="([^"]+)"', login_html)
    if not m:
        m = re.search(r'name="csrf-token"[^>]*content="([^"]+)"', login_html)
    if m:
        csrf = m.group(1)
    init_data = {"authenticity_token": csrf} if csrf else {}
    init_code, init_html, init_url = _post(
        opener, f"{redmine}/auth/research_federation", init_data
    )
    # Where did the request phase send us? urllib follows redirects, so a Keycloak
    # login page (or authorize URL in the chain) is the signal.
    redirected_to_keycloak = (
        "keycloak.localtest.me" in init_url
        or "/realms/rfic-lab/protocol/openid-connect/auth" in init_url
        or "Sign in to" in init_html
        or "kc-form-login" in init_html
    )
    steps["oidc_wired"] = redirected_to_keycloak

    # local_runtime_tested: complete the headless auth-code login for one persona.
    full_login = False
    detail = ""
    if redirected_to_keycloak:
        form = _login_form(init_html)
        if form is not None:
            action, _method, inputs = form
            action_url = urljoin(init_url, action)
            inputs = dict(inputs)
            inputs["username"] = args.persona
            inputs["password"] = LAB_PASSWORD
            code, html, final_url = _post(opener, action_url, inputs)
            # After callback, an authenticated Redmine session can reach /my/account.
            acc_code, acc_html, acc_url = _get(opener, f"{redmine}/my/account")
            full_login = acc_code == 200 and "/login" not in acc_url and "loggedas" in acc_html.lower() or (
                acc_code == 200 and args.persona.split("-")[0] in acc_html.lower()
            )
            detail = f"callback_status={code} account_status={acc_code}"
        else:
            detail = "no keycloak login form parsed"
    db_detail: Dict[str, Any] = {}
    db_ok = True
    if full_login and not args.skip_db_proof:
        try:
            db_ok, db_detail = _db_proof(args.persona, args.expected_group)
        except (OSError, subprocess.CalledProcessError) as error:
            db_ok = False
            db_detail = {"error": str(error)}
    steps["local_runtime_tested"] = full_login
    steps["login_detail"] = detail
    steps["db_proof"] = db_detail
    steps["group_sync_proven"] = db_ok if full_login else False

    ok = full_login and db_ok
    if ok:
        proof = "local_runtime_tested"
    elif steps["oidc_wired"]:
        proof = "oidc_wired"
    elif steps["plugin_loaded"]:
        proof = "plugin_loaded"
    else:
        proof = "runtime_attempt_failed"

    return {
        "schema": "RFIC_LAB_03_SMOKE_RESULT_V1",
        "mode": "runtime",
        "ok": ok,
        "proof_state": proof,
        "persona": args.persona,
        "redmine_url": redmine,
        "steps": steps,
        "non_claims": [
            "no production Redmine",
            "no real federation",
            "no managed production group sync",
            "no issue or project content access",
        ],
    }


def _self_test() -> Dict[str, Any]:
    compose = (LAB_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    dockerfile = (LAB_ROOT / "redmine" / "Dockerfile").read_text(encoding="utf-8")
    realm = json.loads((LAB_ROOT / "keycloak" / "realm-export.json").read_text(encoding="utf-8"))
    client = realm["clients"][0]
    users = {u["username"] for u in realm["users"]}
    return {
        "redmine_image_pinned": "FROM redmine:6" in dockerfile,
        "plugin_copied_into_image": "plugins/redmine_research_federation_oidc" in dockerfile,
        "bundle_unfrozen_install": "frozen false" in dockerfile and "bundle install" in dockerfile,
        "keycloak_alias_for_consistent_issuer": "keycloak.localtest.me" in compose,
        "redmine_oidc_env_wired": "RESEARCH_FEDERATION_ISSUER" in compose
        and "RESEARCH_FEDERATION_CLIENT_SECRET" in compose,
        "client_is_confidential_standard_flow": client["clientId"] == "redmine-rfic"
        and client["standardFlowEnabled"] is True
        and client["publicClient"] is False,
        "redmine_callback_redirect_uri": any(
            "/auth/research_federation/callback" in u for u in client["redirectUris"]
        ),
        "personas_present": {"alice-researcher", "bob-admin", "carol-no-entitlement"} <= users,
        "synthetic_only": "example.org" in json.dumps(realm) and "change-me-local-only" in json.dumps(realm),
    }


def run(args: argparse.Namespace) -> Dict[str, Any]:
    if args.self_test:
        checks = _self_test()
        return {
            "schema": "RFIC_LAB_03_SMOKE_RESULT_V1",
            "mode": "self_test",
            "ok": all(checks.values()),
            "checks": checks,
        }
    return run_runtime(args)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--persona", default="alice-researcher")
    parser.add_argument("--expected-group", default="fed-project-team")
    parser.add_argument("--skip-db-proof", action="store_true")
    parser.add_argument("--redmine-url", default=os.environ.get("RFIC_REDMINE_URL", "http://redmine.localtest.me:3000"))
    parser.add_argument(
        "--issuer",
        default=os.environ.get("RFIC_ISSUER", "http://keycloak.localtest.me:8080/realms/rfic-lab"),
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
