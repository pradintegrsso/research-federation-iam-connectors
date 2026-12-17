#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Smoke checks for RFIC-LAB-06b (Shibboleth IdP -> SATOSA -> OIDC federation proxy).

`--self-test` validates the committed lab assets only (no Docker) and is what
the deterministic test suite calls. Runtime mode drives a real two-hop headless
flow: a synthetic in-script OIDC SP starts an authorization-code flow at
SATOSA's OIDC frontend, SATOSA redirects to its SAML2 backend, the backend
sends an SP-initiated AuthnRequest to a real Shibboleth IdP 5.x, the Password
login form (j_username/j_password) is submitted for a synthetic persona, the
released SAMLResponse is posted back to SATOSA's ACS, SATOSA mints an OIDC
authorization code, the script exchanges it for tokens, calls userinfo, and
bridges the result into the RFIC claim contract via `normalize_claims`.

No production IdP, SP, proxy, or federation is contacted. TLS verification is
disabled only for the lab's own self-signed `satosa-shib.localtest.me`
certificate (generated fresh at container start, never committed) -- the same
pattern used throughout this lab for local-only signing material. The script
never prints private keys, generated secrets, passwords, tokens, or cookies.
"""
from __future__ import annotations

import argparse
import base64
import http.cookiejar
import json
import os
from pathlib import Path
import ssl
import sys
import time
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlparse, parse_qs
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    HTTPSHandler,
    Request,
    build_opener,
)


LAB_ROOT = Path(__file__).resolve().parent
REPO_ROOT = LAB_ROOT.parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from research_federation_iam import (  # noqa: E402
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
)

LAB_PASSWORD = "change-me-local-only"
REQUIRED_SUBJECT = ("voperson_id",)

CLIENT_ID = "rfic-lab06b-synthetic-sp"
CLIENT_SECRET = "change-me-local-only"
REDIRECT_URI = "https://sp.localtest.me/rfic-lab06b-callback"
REQUESTED_USERINFO_CLAIMS = [
    "voperson_id",
    "eduperson_entitlement",
    "eduperson_scoped_affiliation",
    "email",
    "name",
]

# username -> expected runtime outcome (mirrors RFIC-LAB-02's six personas,
# reused unchanged -- canon "Required synthetic personas").
PERSONA_EXPECTATIONS: Dict[str, Dict[str, Any]] = {
    "alice-researcher": {"groups": ["project/team"], "fail_closed": False, "claims": sorted(REQUESTED_USERINFO_CLAIMS)},
    "bob-admin": {"groups": ["project_admin"], "fail_closed": False, "claims": ["eduperson_entitlement", "name", "voperson_id"]},
    "carol-no-entitlement": {"groups": [], "fail_closed": False, "claims": ["eduperson_scoped_affiliation", "email", "name", "voperson_id"]},
    "dave-missing-id": {"groups": [], "fail_closed": True, "claims": []},
    "erin-resource": {"groups": [], "fail_closed": False, "claims": ["eduperson_entitlement", "voperson_id"]},
    "frank-unknown": {"groups": [], "fail_closed": False, "claims": ["eduperson_entitlement", "voperson_id"]},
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


class _InterceptedRedirect(Exception):
    """Raised when the redirect handler catches the final hop back to the
    synthetic SP's redirect_uri -- nothing listens there, so it must never be
    dialed. The intercepted URL carries the OIDC `code` (or `error`)."""

    def __init__(self, url: str) -> None:
        super().__init__(url)
        self.url = url


class _InterceptingRedirectHandler(HTTPRedirectHandler):
    def __init__(self, intercept_prefix: str) -> None:
        super().__init__()
        self.intercept_prefix = intercept_prefix

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        if newurl.startswith(self.intercept_prefix):
            raise _InterceptedRedirect(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _insecure_https_context() -> ssl.SSLContext:
    # Lab-only: satosa-shib.localtest.me presents a fresh self-signed cert
    # generated at container start (never committed). This context is never
    # used for any non-lab, non-localtest.me target.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _opener() -> Any:
    jar = http.cookiejar.CookieJar()
    return build_opener(
        HTTPCookieProcessor(jar),
        HTTPSHandler(context=_insecure_https_context()),
        _InterceptingRedirectHandler(REDIRECT_URI),
    )


def _get(opener: Any, url: str) -> Tuple[str, str]:
    with opener.open(Request(url), timeout=25) as resp:  # noqa: S310 - local lab URL only.
        return resp.read().decode("utf-8", "replace"), resp.geturl()


def _post(opener: Any, url: str, data: Dict[str, str]) -> Tuple[str, str]:
    body = urlencode(data).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with opener.open(req, timeout=25) as resp:  # noqa: S310 - local lab URL only.
        return resp.read().decode("utf-8", "replace"), resp.geturl()


def _json_get(url: str, *, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    req = Request(url, headers={"Accept": "application/json", **(headers or {})})
    with build_opener(HTTPSHandler(context=_insecure_https_context())).open(
        req, timeout=25
    ) as resp:  # noqa: S310 - local lab URL only.
        return json.loads(resp.read().decode("utf-8"))


def _json_post(url: str, data: Dict[str, str], *, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    body = urlencode(data).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            **(headers or {}),
        },
    )
    with build_opener(HTTPSHandler(context=_insecure_https_context())).open(
        req, timeout=25
    ) as resp:  # noqa: S310 - local lab URL only.
        return json.loads(resp.read().decode("utf-8"))


def _wait_for_discovery(base_url: str, timeout_seconds: int) -> Dict[str, Any]:
    deadline = time.time() + timeout_seconds
    last: Optional[str] = None
    while time.time() < deadline:
        try:
            return _json_get(f"{base_url}/.well-known/openid-configuration")
        except (OSError, URLError, HTTPError, json.JSONDecodeError) as exc:
            last = str(exc)
            time.sleep(2)
    raise RuntimeError(f"SATOSA discovery not ready at {base_url}: {last}")


def _saml_response_form(html: str) -> Optional[Tuple[str, Dict[str, str]]]:
    parser = _FormParser()
    parser.feed(html)
    for action, _method, inputs in parser.forms:
        if "SAMLResponse" in inputs and inputs["SAMLResponse"]:
            return action, inputs
    return None


def _shib_login_form(html: str, base_url: str) -> Optional[Tuple[str, Dict[str, str]]]:
    """Find the Shibboleth Password-flow login form (j_username/j_password).

    Confirmed field names from the real shipped views/login.vm template
    (extracted from a local install.sh run of the pinned distribution): the
    form posts to $flowExecutionUrl and contains `j_username` / `j_password`
    text/password inputs plus a `<button type="submit" name="_eventId_proceed">`
    -- a <button>, not an <input>, so it is never captured by _FormParser and
    must be added explicitly when resubmitting.
    """
    parser = _FormParser()
    parser.feed(html)
    for action, _method, inputs in parser.forms:
        if "j_username" in inputs or "j_password" in inputs:
            return urljoin(base_url, action), inputs
    return None


def _advance_through_intermediate_forms(
    opener: Any, html: str, landed_url: str, max_hops: int = 5
) -> Tuple[str, str]:
    """Auto-submit Shibboleth's non-credential intermediate forms.

    Confirmed empirically (2026-07-01): with `idp.storage.htmlLocalStorage`
    at its shipped default (true), the very first SSO landing page is a
    "Loading Session Information" page whose only content is a JS-driven
    auto-submit form (`shib_idp_ls_supported`, `shib_idp_ls_*` hidden
    fields, `_eventId_proceed`) probing browser localStorage support --
    exactly what the page's own `<noscript>` fallback documents ("you must
    press the Continue button once to proceed" for non-JS clients). This
    headless script never runs `doLoad()`, so it submits that form itself,
    leaving every hidden field at its default value (simulating a
    localStorage-unsupported client, same as the noscript path). Capped at
    `max_hops` to avoid ever looping on a page this does not recognize.
    """
    for _ in range(max_hops):
        if _saml_response_form(html) is not None or _shib_login_form(html, landed_url) is not None:
            return html, landed_url
        parser = _FormParser()
        parser.feed(html)
        if not parser.forms:
            return html, landed_url
        action, _method, inputs = parser.forms[0]
        html, landed_url = _post(opener, urljoin(landed_url, action), dict(inputs))
    return html, landed_url


def _authorization_url(base_url: str, backend_name: str, frontend_name: str, state: str) -> str:
    claims_param = json.dumps({"userinfo": {name: None for name in REQUESTED_USERINFO_CLAIMS}})
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": "openid email profile",
        "state": state,
        "claims": claims_param,
    }
    return f"{base_url}/{backend_name}/{frontend_name}/authorization?" + urlencode(params)


def _basic_auth_header() -> Dict[str, str]:
    token = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def _wait_for_idp_login(base_url: str, backend_name: str, frontend_name: str, timeout_seconds: int) -> None:
    """Wait until the IdP accepts SATOSA as a service provider.

    The IdP is healthy before it has SATOSA's metadata: SATOSA starts after it, and
    the IdP then fetches the file and reloads it within 15 seconds. Until then it
    answers every login request with an error page that has no form.
    """
    deadline = time.time() + timeout_seconds
    while True:
        try:
            url = _authorization_url(base_url, backend_name, frontend_name, "rfic-lab06b-readiness")
            html, _landed = _get(_opener(), url)
            parser = _FormParser()
            parser.feed(html)
            if parser.forms:
                return
        except (OSError, _InterceptedRedirect):
            pass
        if time.time() >= deadline:
            raise RuntimeError("the IdP did not accept SATOSA's login request in time")
        time.sleep(2)


def _run_persona(base_url: str, backend_name: str, frontend_name: str, username: str) -> Dict[str, Any]:
    opener = _opener()
    state = f"rfic-lab06b-{username}"
    auth_url = _authorization_url(base_url, backend_name, frontend_name, state)

    detail: Dict[str, Any] = {"username": username}

    # Hop 1: authorization endpoint -> SATOSA's SAML backend redirects to the
    # Shibboleth IdP's SSO endpoint (a normal redirect the opener follows
    # automatically).
    try:
        html, landed_url = _get(opener, auth_url)
    except _InterceptedRedirect as exc:
        detail["unexpected_early_redirect"] = exc.url
        detail["saml_backend_wired"] = False
        detail["code"] = None
        return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)

    detail["saml_backend_wired"] = "idp-shib.localtest.me" in landed_url

    try:
        html, landed_url = _advance_through_intermediate_forms(opener, html, landed_url)
    except _InterceptedRedirect as exc:
        detail["unexpected_intermediate_form_redirect"] = exc.url
        return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)

    saml_form = _saml_response_form(html)
    if saml_form is None:
        # Not already authenticated (no session cookie yet) -- submit the
        # Shibboleth Password login form for this persona.
        login = _shib_login_form(html, landed_url)
        if login is None:
            detail["error"] = "no Shibboleth login form (j_username/j_password) found"
            return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)
        action, inputs = login
        inputs = dict(inputs)
        inputs["j_username"] = username
        inputs["j_password"] = LAB_PASSWORD
        # The submit control is a <button name="_eventId_proceed">, not an
        # <input> -- _FormParser never captures it, so it must be added
        # explicitly (confirmed from the real shipped views/login.vm).
        inputs["_eventId_proceed"] = ""
        try:
            html2, _landed2 = _post(opener, action, inputs)
        except _InterceptedRedirect as exc:
            detail["unexpected_login_redirect"] = exc.url
            return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)
        saml_form = _saml_response_form(html2)

    if saml_form is None:
        detail["error"] = "no SAMLResponse form returned by IdP after login"
        return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)

    acs_action, acs_inputs = saml_form
    detail["saml_response_posted_to"] = acs_action

    # Hop 2: post the released assertion to SATOSA's SAML ACS (browser-
    # mediated HTTP-POST binding). See RFIC-LAB-06's own receipt for the three
    # possible SATOSA-side outcomes (code / error / proxy-level 5xx); the
    # same three shapes apply here since SATOSA's OIDC frontend + backend are
    # otherwise unchanged from 6a.
    code: Optional[str] = None
    oidc_error: Optional[str] = None
    try:
        acs_html, _acs_url = _post(opener, acs_action, acs_inputs)
        detail["acs_response_no_redirect"] = True
        detail["acs_response_excerpt"] = acs_html[:300]
    except _InterceptedRedirect as exc:
        query = parse_qs(urlparse(exc.url).query)
        code = query.get("code", [None])[0]
        oidc_error = query.get("error", [None])[0]
        detail["oidc_callback_url_had_code"] = code is not None
        detail["oidc_callback_error"] = oidc_error
    except HTTPError as exc:
        detail["satosa_proxy_level_error_status"] = exc.code
        detail["satosa_proxy_level_error_excerpt"] = exc.read().decode("utf-8", "replace")[:300]

    if not code:
        return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)

    detail["oidc_frontend_wired"] = True

    token_resp = _json_post(
        f"{base_url}/{frontend_name}/token",
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
        },
        headers=_basic_auth_header(),
    )
    access_token = token_resp.get("access_token")
    if not access_token:
        detail["token_error"] = token_resp
        return _finish(detail, username, subject_present=False, groups=[], fail_closed=True)

    userinfo = _json_get(
        f"{base_url}/{frontend_name}/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    detail["userinfo_claim_keys"] = sorted(userinfo.keys())

    try:
        claims = normalize_claims(userinfo, required_subject_claims=REQUIRED_SUBJECT)
        groups = sorted({entitlement_to_group_name(e, separator="/") for e in claims.entitlements})
        subject_present = bool(claims.subject_key)
        fail_closed = False
    except MissingRequiredClaim:
        groups = []
        subject_present = False
        fail_closed = True

    return _finish(detail, username, subject_present=subject_present, groups=groups, fail_closed=fail_closed)


def _finish(
    detail: Dict[str, Any],
    username: str,
    *,
    subject_present: bool,
    groups: List[str],
    fail_closed: bool,
) -> Dict[str, Any]:
    expected = PERSONA_EXPECTATIONS[username]
    # A claim that silently goes missing must fail the persona, not only a wrong group.
    released = sorted(c for c in detail.get("userinfo_claim_keys", []) if c in REQUESTED_USERINFO_CLAIMS)
    detail.update(
        {
            "subject_present": subject_present,
            "fail_closed": fail_closed,
            "groups": groups,
            "expected_groups": expected["groups"],
            "expected_fail_closed": expected["fail_closed"],
            "expected_claims": expected["claims"],
            "match": groups == expected["groups"]
            and fail_closed == expected["fail_closed"]
            and released == expected["claims"],
            "raw_values_redacted": True,
        }
    )
    return detail


def run_runtime(args: argparse.Namespace) -> Dict[str, Any]:
    base_url = args.satosa_url.rstrip("/")
    discovery = _wait_for_discovery(base_url, args.timeout)
    proxy_up = bool(discovery.get("issuer"))
    oidc_frontend_wired = bool(discovery.get("token_endpoint")) and bool(discovery.get("userinfo_endpoint"))

    _wait_for_idp_login(base_url, args.backend_name, args.frontend_name, args.timeout)
    personas = [
        _run_persona(base_url, args.backend_name, args.frontend_name, name) for name in PERSONA_EXPECTATIONS
    ]
    saml_backend_wired = any(p.get("saml_backend_wired") for p in personas)
    local_runtime_tested = all(p["match"] for p in personas)

    if local_runtime_tested:
        proof_state = "local_runtime_tested"
    elif saml_backend_wired and oidc_frontend_wired:
        proof_state = "oidc_frontend_wired"
    elif saml_backend_wired:
        proof_state = "saml_backend_wired"
    elif proxy_up:
        proof_state = "proxy_up"
    else:
        proof_state = "runtime_attempt_failed"

    return {
        "schema": "RFIC_LAB_06B_SMOKE_RESULT_V1",
        "mode": "runtime",
        "ok": local_runtime_tested,
        "proof_state": proof_state,
        "satosa_url": base_url,
        "sp_role": "synthetic in-script OIDC test client",
        "upstream_idp": "Shibboleth Identity Provider 5.x (real, pinned official distribution)",
        "grades": {
            "proxy_up": proxy_up,
            "saml_backend_wired": saml_backend_wired,
            "oidc_frontend_wired": oidc_frontend_wired,
            "local_runtime_tested": local_runtime_tested,
        },
        "sub_claim_is_hashed_not_asserted_as_durable_subject": True,
        "personas": personas,
        "non_claims": [
            "no production IdP or proxy",
            "no real federation",
            "no metadata registration",
            "no Sirtfi / REFEDS certification",
            "no downstream target service",
            "no production Shibboleth readiness",
        ],
    }


def _self_test() -> Dict[str, Any]:
    idp_dir = LAB_ROOT / "idp"
    satosa_dir = LAB_ROOT / "satosa"

    dockerfile = (idp_dir / "Dockerfile").read_text(encoding="utf-8")
    entrypoint = (idp_dir / "entrypoint.sh").read_text(encoding="utf-8")
    jaas_source = (idp_dir / "jaas" / "RficPersonaLoginModule.java").read_text(encoding="utf-8")
    jaas_config = (idp_dir / "conf-overlay" / "authn" / "jaas.config").read_text(encoding="utf-8")
    authn_props = (idp_dir / "conf-overlay" / "authn" / "rfic-lab06b.properties").read_text(encoding="utf-8")
    password_authn = (idp_dir / "conf-overlay" / "authn" / "password-authn-config.xml").read_text(encoding="utf-8")
    attribute_resolver = (idp_dir / "conf-overlay" / "attribute-resolver.xml").read_text(encoding="utf-8")
    attribute_filter = (idp_dir / "conf-overlay" / "attribute-filter.xml").read_text(encoding="utf-8")
    metadata_providers = (idp_dir / "conf-overlay" / "metadata-providers.xml").read_text(encoding="utf-8")
    relying_party = (idp_dir / "conf-overlay" / "relying-party.xml").read_text(encoding="utf-8")
    custom_registry = (
        idp_dir / "conf-overlay" / "attributes" / "custom" / "rfic-lab06b-vopersonid.properties"
    ).read_text(encoding="utf-8")
    http_ini = (idp_dir / "jetty-base-overlay" / "http.ini").read_text(encoding="utf-8")
    ssl_ini = (idp_dir / "jetty-base-overlay" / "ssl.ini").read_text(encoding="utf-8")
    ssl_context_ini = (idp_dir / "jetty-base-overlay" / "ssl-context.ini").read_text(encoding="utf-8")
    idp_context = (idp_dir / "jetty-base-overlay" / "idp-context.xml").read_text(encoding="utf-8")

    satosa_proxy_conf = (satosa_dir / "proxy_conf.yaml").read_text(encoding="utf-8")
    satosa_internal_attrs = (satosa_dir / "internal_attributes.yaml").read_text(encoding="utf-8")
    satosa_client_db = json.loads((satosa_dir / "client_db.json").read_text(encoding="utf-8"))
    satosa_entrypoint = (satosa_dir / "entrypoint.sh").read_text(encoding="utf-8")

    compose = (LAB_ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    client = satosa_client_db.get(CLIENT_ID, {})

    return {
        "idp_version_pinned": 'ARG IDP_VERSION=5.3.0' in dockerfile and "/archive/${IDP_VERSION}/" in dockerfile and "IDP_SHA256=" in dockerfile,
        "jetty_version_pinned": 'ARG JETTY_VERSION=' in dockerfile and "JETTY_SHA256=" in dockerfile,
        "jetty_ee11_environment": "ee11-webapp" in dockerfile and "ee11-deploy" in dockerfile,
        "jetty_http_and_https_both_enabled": (
            "--add-modules=" in dockerfile
            and ",http," in dockerfile.split("--add-modules=")[1].split("\n")[0]
            and ",ssl," in dockerfile.split("--add-modules=")[1].split("\n")[0]
            and ",https," in dockerfile.split("--add-modules=")[1].split("\n")[0]
        ),
        "jaas_module_compiled_and_staged": "rfic-lab06b-jaas.jar" in dockerfile and "javac" in dockerfile,
        "nashorn_and_asm_jars_pinned": (
            "nashorn-core" in dockerfile
            and "NASHORN_SHA256" in dockerfile
            and "asm-commons" in dockerfile
            and "asm-tree" in dockerfile
            and "asm-util" in dockerfile
        ),
        "entrypoint_installs_fresh_every_start": "install.sh" in entrypoint and "--noPrompt" in entrypoint,
        "entrypoint_stages_jaas_jar_into_edit_webapp": "edit-webapp/WEB-INF/lib" in entrypoint,
        "entrypoint_stages_nashorn_jars_into_edit_webapp": "rfic-lab06b-webapp-libs" in entrypoint,
        "entrypoint_rebuilds_war": "bin/build.sh" in entrypoint,
        "entrypoint_fetches_satosa_metadata_in_background": "RFIC_SATOSA_METADATA_URL" in entrypoint and "&" in entrypoint,
        "jaas_module_zero_external_deps": "import javax.security.auth" in jaas_source
        and "import " not in jaas_source.replace("import javax.security.auth", "")
        .replace("import java.io", "")
        .replace("import java.security", "")
        .replace("import java.util", ""),
        "jaas_module_hardcodes_six_personas": all(
            name in jaas_source for name in PERSONA_EXPECTATIONS
        ),
        "jaas_config_references_persona_login_module": "net.rficlab.lab06b.RficPersonaLoginModule" in jaas_config,
        "authn_flows_password_enabled": "idp.authn.flows = Password" in authn_props,
        "authn_jaas_names_set": "idp.authn.JAAS.loginConfigNames = ShibUserPassAuth" in authn_props,
        "password_authn_uses_jaas_validator_only": (
            '<ref bean="shibboleth.JAASValidator" />' in password_authn
            and '<ref bean="shibboleth.LDAPValidator"' not in password_authn
        ),
        "resolver_uses_principal_from_resolution_context": "resolutionContext.getPrincipal()" in attribute_resolver,
        "resolver_script_data_connector_present": 'xsi:type="ScriptedDataConnector"' in attribute_resolver
        and "connectorResults" in attribute_resolver,
        "resolver_uses_bare_default_namespace_no_ad_dc_prefix": (
            "xmlns:ad=" not in attribute_resolver and "xmlns:dc=" not in attribute_resolver
        ),
        "resolver_dave_missing_id_has_no_vopersonid_branch": '"dave-missing-id": {' not in attribute_resolver,
        "resolver_five_attribute_definitions_present": all(
            f'id="{aid}"' in attribute_resolver
            for aid in ("voPersonID", "eduPersonEntitlement", "eduPersonScopedAffiliation", "mail", "displayName")
        ),
        "custom_registry_pins_vopersonid_oid": (
            "id=voPersonID" in custom_registry
            and "urn:oid:1.3.6.1.4.1.25178.4.1.6" in custom_registry
            and "transcoder=SAML2StringTranscoder" in custom_registry
        ),
        "filter_releases_all_five_attributes": all(
            f'attributeID="{aid}"' in attribute_filter
            for aid in ("voPersonID", "eduPersonEntitlement", "eduPersonScopedAffiliation", "mail", "displayName")
        ),
        "metadata_provider_is_filesystem_fail_soft": (
            'xsi:type="FilesystemMetadataProvider"' in metadata_providers
            and 'failFastInitialization="false"' in metadata_providers
        ),
        "relying_party_disables_assertion_encryption": (
            '<bean parent="SAML2.SSO" p:encryptAssertions="false" />' in relying_party
        ),
        "http_ini_binds_all_interfaces": "jetty.http.host=0.0.0.0" in http_ini,
        "ssl_ini_binds_all_interfaces_on_8443": (
            "jetty.ssl.host=0.0.0.0" in ssl_ini and "jetty.ssl.port=8443" in ssl_ini
        ),
        "ssl_context_ini_sets_keystore_password": "jetty.sslContext.keyStorePassword=" in ssl_context_ini,
        "entrypoint_generates_fresh_jetty_keystore": (
            "keystore.p12" in entrypoint and "openssl pkcs12 -export" in entrypoint
        ),
        "idp_context_uses_ee11_webapp_context": "org.eclipse.jetty.ee11.webapp.WebAppContext" in idp_context,
        "satosa_base_is_distinct_from_6a": "satosa-shib.localtest.me:8446" in satosa_proxy_conf,
        "satosa_straight_through_no_microservices": "MICRO_SERVICES: []" in satosa_proxy_conf,
        "satosa_internal_attributes_unchanged_mediation": (
            'saml: ["voPersonID"]' in satosa_internal_attrs and "openid: [voperson_id]" in satosa_internal_attrs
        ),
        "satosa_client_registered_with_secret_and_redirect": (
            client.get("client_id") == CLIENT_ID
            and client.get("client_secret") == CLIENT_SECRET
            and REDIRECT_URI in client.get("redirect_uris", [])
        ),
        "satosa_fetches_idp_metadata_over_internal_network": "RFIC_IDP_METADATA_URL" in satosa_entrypoint,
        "compose_wires_both_services_with_health_ordering": (
            "idp-shib" in compose and "satosa" in compose and "condition: service_healthy" in compose
        ),
        "compose_no_eduGAIN_or_federation_registration": "eduGAIN" not in compose,
    }


def run(args: argparse.Namespace) -> Dict[str, Any]:
    self_test = _self_test()
    if args.self_test:
        return {
            "schema": "RFIC_LAB_06B_SMOKE_RESULT_V1",
            "mode": "self_test",
            "ok": all(self_test.values()),
            "checks": self_test,
        }
    return run_runtime(args)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("--self-test", action="store_true", help="Validate local files only")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--backend-name", default="Saml2")
    parser.add_argument("--frontend-name", default="OIDC")
    parser.add_argument(
        "--satosa-url",
        default=os.environ.get("RFIC_SATOSA_URL", "https://satosa-shib.localtest.me:8446"),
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
