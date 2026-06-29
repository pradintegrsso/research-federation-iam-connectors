# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs" / "matrices" / "senaite_source_spec_matrix.json"
MATRIX_MD = ROOT / "docs" / "SENAITE_SOURCE_SPEC_MATRIX.md"
CONNECTOR_README = ROOT / "connectors" / "lims" / "senaite" / "README.md"


def test_senaite_matrix_is_valid_and_pinned_to_public_source() -> None:
    matrix = json.loads(MATRIX.read_text())

    assert matrix["schema"] == "RFIC_SENAITE_SOURCE_SPEC_MATRIX_V1"
    assert matrix["status"] == "SOURCE_BACKED_MATRIX"
    assert matrix["source"]["core_repo"] == "https://github.com/senaite/senaite.core"
    assert matrix["source"]["captured_head"] == "039c7e7cfa01d08817bdd48684ebc9c01989b334"
    assert matrix["source"]["source_copied_into_repo"] is False
    assert len(matrix["features"]) == 12


def test_senaite_matrix_feature_ids_are_unique_and_documented() -> None:
    matrix = json.loads(MATRIX.read_text())
    feature_ids = [feature["id"] for feature in matrix["features"]]
    md = MATRIX_MD.read_text()

    assert len(feature_ids) == len(set(feature_ids))
    for feature_id in feature_ids:
        assert feature_id in md


def test_senaite_matrix_marks_sensitive_and_mutating_surfaces() -> None:
    matrix = json.loads(MATRIX.read_text())
    by_id = {feature["id"]: feature for feature in matrix["features"]}

    assert by_id["SN-F06"]["security_sensitive"] is True
    assert by_id["SN-F07"]["security_sensitive"] is True
    assert by_id["SN-F08"]["security_sensitive"] is True
    assert by_id["SN-F09"]["mutation_surface"] is True
    assert by_id["SN-F12"]["helper_coverage"] == "COVERED_BY_ASSERT_NO_LAB_DATA_FIELDS"


def test_senaite_next_build_forbids_live_and_lab_data_scope() -> None:
    matrix = json.loads(MATRIX.read_text())
    forbidden = set(matrix["next_build"]["forbidden"])

    assert "live SENAITE contact" in forbidden
    assert "JSON API calls" in forbidden
    assert "Plone user or group mutation" in forbidden
    assert "sample, instrument, biospecimen, patient, result, or report data handling" in forbidden


def test_senaite_lane_readme_points_to_matrix_and_rejects_runtime_claim() -> None:
    readme = CONNECTOR_README.read_text()

    assert "source_mapped_helper_offline_tested" in readme
    assert "does not call SENAITE" in readme
    assert "SENAITE_SOURCE_SPEC_MATRIX.md" in readme
