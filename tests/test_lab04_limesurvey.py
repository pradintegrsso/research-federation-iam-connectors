# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "limesurvey-admin-identity"
COMPOSE = LAB / "docker-compose.yml"
SMOKE = LAB / "smoke.py"


def test_lab04_compose_is_local_only_synthetic() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    lower = text.lower()
    for term in ["ne" + "xus", "access" + "atlas", "zf" + "_entra", "guardian" + "prime", "equi" + "lens"]:
        assert term not in lower
    assert "martialblog/limesurvey:6-apache" in text
    assert "mariadb:11" in text
    assert "change-me-local-only" in text
    assert "example.org" in text
    assert "eduGAIN" not in text and "DFN" not in text


def test_lab04_smoke_uses_native_import_and_db_verification() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    # Native LimeSurvey import endpoint + DB-based verification (RC disabled).
    assert "userManagement/importUsers" in text
    assert "lime_users" in text
    assert "build_admin_user" in text
    assert "assert_no_survey_response_fields" in text
    # The documented format gap is acknowledged in-lab.
    assert "render_admin_user_import_csv" in text


def test_lab04_smoke_has_boundary_non_claims() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "no survey-response data" in text
    assert "no participant flow" in text
    assert "no RemoteControl mutation" in text


def test_lab04_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_04_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True
    assert payload["checks"]["password_never_transported"] is True
    assert payload["checks"]["survey_response_boundary_enforced"] is True


def test_lab04_runtime_receipts_are_ignored_by_default() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    assert "receipts/*.runtime.json" in ignore
    assert ".env" in ignore
