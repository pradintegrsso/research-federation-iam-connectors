#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Smoke checks for RFIC-LAB-02 (SimpleSAMLphp SAML attribute release).

`--self-test` validates the committed lab assets only (no Docker) and is what the
deterministic test suite calls. Runtime mode drives a real IdP-initiated SAML SSO
against the local SimpleSAMLphp IdP for each synthetic persona, parses the
released assertion, bridges the SAML attributes into the RFIC claim contract, and
checks the expected group / fail-closed outcome.

The Service Provider is a synthetic in-script test client: it consumes the real
assertion the IdP releases. No production federation endpoint, institutional IdP,
or target service is contacted. The script never prints private keys, generated
secrets, passwords, or cookies.
"""
from __future__ import annotations

import argparse
import base64
import http.cookiejar
import json
import os
from pathlib import Path
import re
import sys
import time
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener
from xml.etree import ElementTree as ET


LAB_ROOT = Path(__file__).resolve().parent
REPO_ROOT = LAB_ROOT.parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from research_federation_iam import (  # noqa: E402
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
    saml_attributes_to_claims,
)

SP_ENTITY_ID = "https://sp.localtest.me/synthetic-rfic-sp"
SAML_ASSERTION_NS = "urn:oasis:names:tc:SAML:2.0:assertion"
LAB_PASSWORD = "change-me-local-only"
REQUIRED_SUBJECT = ("voperson_id",)

# username -> expected runtime outcome.
PERSONA_EXPECTATIONS: Dict[str, Dict[str, Any]] = {
    "alice-researcher": {"groups": ["project/team"], "fail_closed": False},
    "bob-admin": {"groups": ["project_admin"], "fail_closed": False},
    "carol-no-entitlement": {"groups": [], "fail_closed": False},
    "dave-missing-id": {"groups": [], "fail_closed": True},
    "erin-resource": {"groups": [], "fail_closed": False},
    "frank-unknown": {"groups": [], "fail_closed": False},
}


class _FormParser(HTMLParser):
    """Collect HTML forms as (action, method, {input_name: value})."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: List[Tuple[str, str, Dict[str, str]]] = []
        self._current: Optional[Tuple[str, str, Dict[str, str]]] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "form":
            self._current = (a.get("action", ""), a.get("method", "get").lower(), {})
        elif tag == "input" and self._current is not None:
            name = a.get("name")
            if name:
                self._current[2][name] = a.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "form" and self._current is not None:
            self.forms.append(self._current)
            self._current = None


def _opener() -> Any:
    jar = http.cookiejar.CookieJar()
    return build_opener(HTTPCookieProcessor(jar))


def _get(opener: Any, url: str) -> Tuple[str, str]:
    with opener.open(Request(url), timeout=20) as resp:  # noqa: S310 - local lab URL only.
        return resp.read().decode("utf-8", "replace"), resp.geturl()


def _post(opener: Any, url: str, data: Dict[str, str]) -> Tuple[str, str]:
    body = urlencode(data).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with opener.open(req, timeout=20) as resp:  # noqa: S310 - local lab URL only.
        return resp.read().decode("utf-8", "replace"), resp.geturl()


def _wait_for_idp(idp_url: str, timeout_seconds: int) -> bool:
    deadline = time.time() + timeout_seconds
    metadata_url = f"{idp_url}/module.php/saml/idp/metadata"
    last = None
    while time.time() < deadline:
        try:
            opener = _opener()
            _get(opener, metadata_url)
            return True
        except (OSError, URLError, HTTPError) as exc:
            last = str(exc)
            time.sleep(2)
    raise RuntimeError(f"IdP not ready at {metadata_url}: {last}")


def _login_form(html: str, base_url: str) -> Tuple[str, Dict[str, str]]:
    parser = _FormParser()
    parser.feed(html)
    # The exampleauth login form carries username + password fields.
    for action, _method, inputs in parser.forms:
        keys = {k.lower() for k in inputs}
        if "username" in keys or "password" in keys or any("authstate" in k.lower() for k in inputs):
            return urljoin(base_url, action), inputs
    if parser.forms:
        action, _m, inputs = parser.forms[0]
        return urljoin(base_url, action), inputs
    raise RuntimeError("no login form found on IdP page")


def _saml_response_from(html: str) -> Optional[str]:
    parser = _FormParser()
    parser.feed(html)
    for _action, _method, inputs in parser.forms:
        for name, value in inputs.items():
            if name == "SAMLResponse" and value:
                return value
    match = re.search(r'name="SAMLResponse"\s+value="([^"]+)"', html)
    return match.group(1) if match else None


def _attributes_from_assertion(saml_response_b64: str) -> Dict[str, List[str]]:
    xml = base64.b64decode(saml_response_b64)
    # Defence-in-depth against XXE / billion-laughs without adding a third-party
    # XML dependency: a SAML assertion never legitimately carries a DTD, so reject
    # any DOCTYPE or entity declaration before handing the bytes to the stdlib
    # parser (which already does not resolve external entities).
    lowered = xml.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise ValueError("SAML assertion contains a DTD/entity declaration; refusing to parse")
    root = ET.fromstring(xml)
    attributes: Dict[str, List[str]] = {}
    for attr in root.iter(f"{{{SAML_ASSERTION_NS}}}Attribute"):
        name = attr.get("Name")
        if not name:
            continue
        values = [
            (v.text or "")
            for v in attr.findall(f"{{{SAML_ASSERTION_NS}}}AttributeValue")
        ]
        attributes[name] = [v for v in values if v]
    return attributes


def _authenticate(opener: Any, idp_url: str, username: str) -> Dict[str, List[str]]:
    sso_url = (
        f"{idp_url}/module.php/saml/idp/singleSignOnService?"
        + urlencode({"spentityid": SP_ENTITY_ID})
    )
    html, current = _get(opener, sso_url)
    saml_response = _saml_response_from(html)
    if saml_response is None:
        action, inputs = _login_form(html, current)
        inputs = dict(inputs)
        inputs["username"] = username
        inputs["password"] = LAB_PASSWORD
        html, _current = _post(opener, action, inputs)
        saml_response = _saml_response_from(html)
    if saml_response is None:
        raise RuntimeError(f"no SAMLResponse returned for {username}")
    return _attributes_from_assertion(saml_response)


def _check_persona(idp_url: str, username: str) -> Dict[str, Any]:
    opener = _opener()
    attributes = _authenticate(opener, idp_url, username)
    bridged = saml_attributes_to_claims(attributes)
    try:
        claims = normalize_claims(bridged, required_subject_claims=REQUIRED_SUBJECT)
        groups = sorted(
            {entitlement_to_group_name(e, separator="/") for e in claims.entitlements}
        )
        subject_present = bool(claims.subject_key)
        fail_closed = False
    except MissingRequiredClaim:
        groups = []
        subject_present = False
        fail_closed = True

    expected = PERSONA_EXPECTATIONS[username]
    return {
        "username": username,
        "released_attribute_names": sorted(attributes.keys()),
        "subject_present": subject_present,
        "fail_closed": fail_closed,
        "groups": groups,
        "expected_groups": expected["groups"],
        "expected_fail_closed": expected["fail_closed"],
        "match": groups == expected["groups"] and fail_closed == expected["fail_closed"],
        "raw_values_redacted": True,
    }


def _self_test() -> Dict[str, Any]:
    authsources = (LAB_ROOT / "idp" / "config" / "authsources.php").read_text(encoding="utf-8")
    config = (LAB_ROOT / "idp" / "config" / "config.php").read_text(encoding="utf-8")
    hosted = (LAB_ROOT / "idp" / "metadata" / "saml20-idp-hosted.php").read_text(encoding="utf-8")
    sp_remote = (LAB_ROOT / "idp" / "metadata" / "saml20-sp-remote.php").read_text(encoding="utf-8")
    personas = [
        "alice-researcher",
        "bob-admin",
        "carol-no-entitlement",
        "dave-missing-id",
        "erin-resource",
        "frank-unknown",
    ]
    checks = {
        "personas_present": all(f"{name}:{LAB_PASSWORD}" in authsources for name in personas),
        "voperson_oid_used": "urn:oid:1.3.6.1.4.1.25178.4.1.6" in authsources,
        "entitlement_oid_used": "urn:oid:1.3.6.1.4.1.5923.1.1.1.7" in authsources,
        "dave_has_no_voperson_id": "dave-missing-id"
        in authsources
        and authsources.count("urn:oid:1.3.6.1.4.1.25178.4.1.6") == 5,
        "saml20_idp_enabled": "'enable.saml20-idp' => true" in config,
        "exampleauth_enabled": "'exampleauth' => true" in config,
        "uri_nameformat": "attrname-format:uri" in hosted,
        "single_trusted_sp": sp_remote.count("$metadata[") == 1 and SP_ENTITY_ID in sp_remote,
        "no_authnrequest_validation": "'validate.authnrequest' => false" in sp_remote,
    }
    return checks


def run(args: argparse.Namespace) -> Dict[str, Any]:
    self_test = _self_test()
    if args.self_test:
        return {
            "schema": "RFIC_LAB_02_SMOKE_RESULT_V1",
            "mode": "self_test",
            "ok": all(self_test.values()),
            "checks": self_test,
        }

    _wait_for_idp(args.idp_url, timeout_seconds=args.timeout)
    personas = [_check_persona(args.idp_url, name) for name in PERSONA_EXPECTATIONS]
    ok = all(p["match"] for p in personas)
    return {
        "schema": "RFIC_LAB_02_SMOKE_RESULT_V1",
        "mode": "runtime",
        "ok": ok,
        "proof_state": "local_runtime_tested" if ok else "runtime_attempt_failed",
        "idp_url": args.idp_url,
        "sp_role": "synthetic in-script test client",
        "personas": personas,
        "non_claims": [
            "no production IdP",
            "no real federation",
            "no metadata registration",
            "no Sirtfi / REFEDS certification",
            "no target service",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("--self-test", action="store_true", help="Validate local files only")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument(
        "--idp-url",
        default=os.environ.get("RFIC_SSP_IDP_URL", "http://idp.localtest.me:8081"),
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
