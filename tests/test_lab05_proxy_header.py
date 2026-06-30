# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "proxy-header-identity"
COMPOSE = LAB / "docker-compose.yml"
SMOKE = LAB / "smoke.py"
GATEWAY = LAB / "gateway" / "app.py"
ECHO = LAB / "echo" / "app.py"


def test_lab05_compose_is_neutral_and_local_only() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    lower = text.lower()
    for term in ["ne" + "xus", "access" + "atlas", "zf" + "_entra", "guardian" + "prime", "equi" + "lens"]:
        assert term not in lower
    assert "gateway" in text and "echo" in text
    # No product image is pulled as the upstream; both services build locally
    # from neutral Dockerfiles. Product names appear only in disclaimer prose.
    assert "image:" not in text


def test_lab05_gateway_strips_spoof_and_fails_closed() -> None:
    text = GATEWAY.read_text(encoding="utf-8")
    assert "strip_spoofed_identity_headers" in text
    assert "build_identity_headers" in text
    assert "MissingRequiredClaim" in text
    assert "fail closed" in text
    # Hop-by-hop / control headers are not forwarded as identity.
    assert "x-lab-persona" in text.lower()


def test_lab05_echo_is_a_neutral_header_reflector() -> None:
    text = ECHO.read_text(encoding="utf-8")
    assert "received_headers" in text
    # Plain stdlib header reflector, no product framework or client.
    assert "http.server" in text


def test_lab05_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_05_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True
    for key in ("durable_subject_is_user_header", "spoof_stripped", "fail_closed_on_missing_subject", "no_secret_headers"):
        assert payload["checks"][key] is True


def test_lab05_smoke_has_non_claims() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "no production support for any product" in text
    assert "no password/token/cookie persisted by RFIC" in text


def test_lab05_runtime_receipts_are_ignored_by_default() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    assert "receipts/*.runtime.json" in ignore
    assert ".env" in ignore
