# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "connectors" / "limesurvey" / "upstream_source" / "AuthHelmholtzAAI"
MATRIX = ROOT / "docs" / "matrices" / "limesurvey_source_spec_matrix.json"
MATRIX_MD = ROOT / "docs" / "LIMESURVEY_SOURCE_SPEC_MATRIX.md"


def test_limesurvey_matrix_is_valid_and_pinned_to_upstream_head() -> None:
    matrix = json.loads(MATRIX.read_text())

    assert matrix["schema"] == "RFIC_LIMESURVEY_SOURCE_SPEC_MATRIX_V1"
    assert matrix["status"] == "SOURCE_BACKED_MATRIX"
    assert matrix["source"]["captured_head"] == "d44eacee6c944211594d5acab172bf08a61b8b76"
    assert matrix["source"]["license"] == "MIT"
    assert len(matrix["features"]) == 12


def test_limesurvey_matrix_feature_ids_are_unique_and_documented() -> None:
    matrix = json.loads(MATRIX.read_text())
    feature_ids = [feature["id"] for feature in matrix["features"]]
    md = MATRIX_MD.read_text()

    assert len(feature_ids) == len(set(feature_ids))
    for feature_id in feature_ids:
        assert feature_id in md


def test_limesurvey_matrix_tokens_are_backed_by_source_files() -> None:
    matrix = json.loads(MATRIX.read_text())

    for feature in matrix["features"]:
        source_blob = "\n".join((UPSTREAM / filename).read_text() for filename in feature["source_files"])
        missing = [token for token in feature["evidence_tokens"] if token not in source_blob]
        assert not missing, f"{feature['id']} missing source tokens: {missing}"


def test_limesurvey_matrix_marks_mutating_and_security_sensitive_surfaces() -> None:
    matrix = json.loads(MATRIX.read_text())
    by_id = {feature["id"]: feature for feature in matrix["features"]}

    assert by_id["LS-F06"]["mutation_surface"] is True
    assert by_id["LS-F07"]["mutation_surface"] is True
    assert by_id["LS-F08"]["mutation_surface"] is True
    assert by_id["LS-F11"]["mutation_surface"] is True
    assert by_id["LS-F09"]["security_sensitive"] is True
    assert by_id["LS-F10"]["security_sensitive"] is True


def test_limesurvey_next_build_forbids_live_and_token_scope() -> None:
    matrix = json.loads(MATRIX.read_text())
    forbidden = set(matrix["next_build"]["forbidden"])

    assert "live LimeSurvey contact" in forbidden
    assert "OIDC token handling" in forbidden
    assert "RemoteControl authentication" in forbidden
    assert "group/user mutation" in forbidden
    assert "survey response handling" in forbidden
