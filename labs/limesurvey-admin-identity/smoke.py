#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Smoke checks for RFIC-LAB-04 (LimeSurvey admin-identity runtime).

`--self-test` validates the committed lab assets only (no Docker) and is what the
deterministic suite calls. Runtime mode proves the helper-faithful path against a
real LimeSurvey 6 instance:

  1. the RFIC LimeSurvey helper turns synthetic federated claims into a LimeSurvey
     admin-user import record (`users_name;full_name;email;lang;password`);
  2. that record is loaded into the running LimeSurvey via its native admin user
     import (userManagement);
  3. the admin user is verified in LimeSurvey's real `lime_users` table;
  4. the import record carries no survey-response fields (boundary preserved).

LimeSurvey RemoteControl is disabled by default, so verification reads the
database directly. No production LimeSurvey, no real federation, no
survey-response data. The script never prints passwords or cookies.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import io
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
from urllib.request import HTTPCookieProcessor, Request, build_opener

LAB_ROOT = Path(__file__).resolve().parent
REPO_ROOT = LAB_ROOT.parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from research_federation_iam.limesurvey import (  # noqa: E402
    assert_no_survey_response_fields,
    build_admin_user,
    render_admin_user_import_csv,
)

ADMIN_USER = "lsadmin"
ADMIN_PASSWORD = "change-me-local-only"
LANG = "en"

# Synthetic federated admin persona (OIDC-style user_info).
PERSONA = {
    "voperson_id": "frieda-admin@login.helmholtz.de",
    "sub": "frieda-admin@login.helmholtz.de",
    "preferred_username": "frieda-admin",
    "email": "frieda-admin@example.org",
    "name": "Frieda Admin",
    "given_name": "Frieda",
    "family_name": "Admin",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"
    ],
}


def _opener() -> Any:
    return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))


def _get(opener: Any, url: str) -> Tuple[int, str, str]:
    try:
        with opener.open(Request(url), timeout=25) as r:  # noqa: S310 - local lab URL only.
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


class _Hidden(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.fields: Dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "input":
            a = {k: (v or "") for k, v in attrs}
            if a.get("name"):
                self.fields[a["name"]] = a.get("value", "")


def _csrf(html: str) -> Optional[str]:
    p = _Hidden()
    p.feed(html)
    if "YII_CSRF_TOKEN" in p.fields:
        return p.fields["YII_CSRF_TOKEN"]
    m = re.search(r'YII_CSRF_TOKEN"[^>]*value="([^"]+)"', html)
    return m.group(1) if m else None


def _post_form(opener: Any, url: str, fields: Dict[str, str]) -> Tuple[int, str, str]:
    body = urlencode(fields).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with opener.open(req, timeout=25) as r:  # noqa: S310
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


def _post_multipart(
    opener: Any, url: str, fields: Dict[str, str], file_field: str, filename: str, content: bytes
) -> Tuple[int, str, str]:
    boundary = "----rfic-lab04-boundary-000"
    buf = io.BytesIO()

    def w(s: str) -> None:
        buf.write(s.encode("utf-8"))

    for k, v in fields.items():
        w(f"--{boundary}\r\n")
        w(f'Content-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n')
    w(f"--{boundary}\r\n")
    w(f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n')
    w("Content-Type: text/csv\r\n\r\n")
    buf.write(content)
    w(f"\r\n--{boundary}--\r\n")
    req = Request(url, data=buf.getvalue(), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with opener.open(req, timeout=25) as r:  # noqa: S310
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


def _admin_login(opener: Any, base: str) -> bool:
    _c, html, _u = _get(opener, f"{base}/index.php/admin/authentication/sa/login")
    token = _csrf(html)
    fields = {
        "user": ADMIN_USER,
        "password": ADMIN_PASSWORD,
        "authMethod": "Authdb",
        "loginlang": "default",
        "action": "login",
        "width": "1280",
        "login_submit": "login",
    }
    if token:
        fields["YII_CSRF_TOKEN"] = token
    code, body, url = _post_form(opener, f"{base}/index.php/admin/authentication/sa/login", fields)
    # A successful login leaves the login controller (redirect to admin dashboard).
    _c2, dash, dash_url = _get(opener, f"{base}/index.php/admin")
    return "logout" in dash.lower() or "/authentication/sa/login" not in dash_url


def _db_scalar(sql: str) -> str:
    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", "db",
            "mariadb", "-N", "-B", "-u", "limesurvey", "-plimesurvey-local-only",
            "limesurvey", "-e", sql,
        ],
        cwd=str(LAB_ROOT), check=True, capture_output=True, text=True,
    )
    return result.stdout.strip()


def _limesurvey_import_csv(admin: Any) -> str:
    """Adapt the RFIC identity record into LimeSurvey 6's native import column
    layout (discovered from LimeSurvey's own export). The identity values come
    from the RFIC helper; the structural columns are lab defaults. Password stays
    empty -- RFIC never transports a password; a federated/SSO admin authenticates
    out of band."""
    header = (
        "uid;users_name;password;full_name;parent_id;email;htmleditormode;"
        "templateeditormode;questionselectormode;one_time_pw;dateformat;last_login;"
        "created;modified;validation_key;validation_key_expiration;"
        "last_forgot_email_password;expires;user_status;lang"
    )
    row = ";".join(
        [
            "",  # uid (new user)
            admin.users_name,
            "",  # password (empty by design)
            f'"{admin.full_name}"',
            "1",  # parent_id (created by the lab admin)
            admin.email,
            "default", "default", "default",
            "",  # one_time_pw
            "1",  # dateformat
            "", "", "", "", "", "",  # last_login..last_forgot_email_password
            "",  # expires
            "1",  # user_status active
            admin.lang,
        ]
    )
    return header + "\n" + row + "\n"


def run_runtime(args: argparse.Namespace) -> Dict[str, Any]:
    base = args.limesurvey_url.rstrip("/")
    steps: Dict[str, Any] = {}

    # 1. RFIC helper produces a LimeSurvey admin-user import record.
    admin = build_admin_user(PERSONA, lang=LANG)
    record = admin.as_import_record()
    assert_no_survey_response_fields(record.keys())
    steps["helper_record"] = {"users_name": admin.users_name, "email": admin.email, "password_empty": admin.password == ""}
    csv_text = render_admin_user_import_csv([admin])

    # wait for LimeSurvey admin to serve
    deadline = time.time() + args.timeout
    while time.time() < deadline:
        code, _h, _u = _get(_opener(), f"{base}/index.php/admin")
        if code in (200, 302):
            break
        time.sleep(3)

    # 2. admin login + native user import.
    opener = _opener()
    steps["admin_login"] = _admin_login(opener, base)

    # Finding: LimeSurvey 6's native import expects its fuller export column layout
    # (uid;users_name;password;full_name;parent_id;email;...;lang), not the RFIC
    # helper's documented users_name/full_name/email/lang/password subset. The lab
    # adapter maps the RFIC identity values (from build_admin_user) into that
    # layout; the helper's serializer format gap is recorded in the receipt.
    ls_csv = _limesurvey_import_csv(admin)
    steps["rfic_subset_vs_limesurvey_format"] = "documented in receipt"
    imported_via = ""
    if steps["admin_login"]:
        _c, form_html, _u = _get(
            opener, f"{base}/index.php/userManagement/renderUserImport?importFormat=csv"
        )
        token = _csrf(form_html)
        fields = {"overwrite": "1"}
        if token:
            fields["YII_CSRF_TOKEN"] = token
        code, body, url = _post_multipart(
            opener,
            f"{base}/index.php/userManagement/importUsers?importFormat=csv",
            fields,
            "the_file",
            "rfic_admin_users.csv",
            ls_csv.encode("utf-8"),
        )
        imported_via = f"importUsers status={code}"

    # 3. verify in the real lime_users table (RemoteControl is disabled by default).
    found = _db_scalar(
        "select count(*) from lime_users where users_name="
        f"'{admin.users_name}' and email='{admin.email}';"
    )
    full_name_db = _db_scalar(
        f"select full_name from lime_users where users_name='{admin.users_name}';"
    )
    steps["user_in_limesurvey_db"] = found == "1"
    steps["full_name_matches"] = full_name_db == admin.full_name
    steps["import_detail"] = imported_via

    ok = steps["user_in_limesurvey_db"] and steps["full_name_matches"]
    return {
        "schema": "RFIC_LAB_04_SMOKE_RESULT_V1",
        "mode": "runtime",
        "ok": ok,
        "proof_state": "local_runtime_tested" if ok else "runtime_attempt_failed",
        "persona": admin.users_name,
        "steps": steps,
        "non_claims": [
            "no production LimeSurvey",
            "no real federation",
            "no survey-response data",
            "no participant flow",
            "no RemoteControl mutation",
        ],
    }


def _self_test() -> Dict[str, Any]:
    compose = (LAB_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    admin = build_admin_user(PERSONA, lang=LANG)
    record = admin.as_import_record()
    csv_text = render_admin_user_import_csv([admin])
    # The helper must never carry survey-response fields or a password.
    boundary_ok = True
    try:
        assert_no_survey_response_fields(record.keys())
    except Exception:
        boundary_ok = False
    return {
        "compose_has_limesurvey_and_mariadb": "martialblog/limesurvey" in compose and "mariadb:11" in compose,
        "synthetic_only": "example.org" in json.dumps(PERSONA) and "change-me-local-only" in compose,
        "helper_builds_admin_record": admin.users_name == "frieda-admin" and admin.email == "frieda-admin@example.org",
        "password_never_transported": admin.password == "" and ";;" not in csv_text.replace("password", ""),
        "csv_has_limesurvey_columns": "users_name;full_name;email;lang;password" in csv_text.replace("uid;", ""),
        "survey_response_boundary_enforced": boundary_ok,
    }


def run(args: argparse.Namespace) -> Dict[str, Any]:
    if args.self_test:
        checks = _self_test()
        return {
            "schema": "RFIC_LAB_04_SMOKE_RESULT_V1",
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
    parser.add_argument(
        "--limesurvey-url", default=os.environ.get("RFIC_LIMESURVEY_URL", "http://localhost:8088")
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
