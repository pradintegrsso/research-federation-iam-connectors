# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs" / "matrices" / "openelis_source_spec_matrix.json"
MATRIX_MD = ROOT / "docs" / "OPENELIS_SOURCE_SPEC_MATRIX.md"
CONNECTOR_README = ROOT / "connectors" / "lims" / "openelis" / "README.md"


def test_openelis_matrix_is_valid_and_pinned_to_public_source() -> None:
    matrix = json.loads(MATRIX.read_text())

    assert matrix["schema"] == "RFIC_OPENELIS_SOURCE_SPEC_MATRIX_V1"
    assert matrix["status"] == "SOURCE_BACKED_MATRIX"
    assert matrix["source"]["core_repo"] == "https://github.com/DIGI-UW/OpenELIS-Global-2"
    assert matrix["source"]["captured_head"] == "8af0bf8fcbda18baff0ed651ce80216fa64834a5"
    assert matrix["source"]["license"] == "MPL-2.0"
    assert matrix["source"]["source_copied_into_repo"] is False
    assert len(matrix["features"]) == 14


def test_openelis_matrix_feature_ids_are_unique_and_documented() -> None:
    matrix = json.loads(MATRIX.read_text())
    feature_ids = [feature["id"] for feature in matrix["features"]]
    md = MATRIX_MD.read_text()

    assert len(feature_ids) == len(set(feature_ids))
    for feature_id in feature_ids:
        assert feature_id in md


def test_openelis_matrix_marks_sensitive_and_mutating_surfaces() -> None:
    matrix = json.loads(MATRIX.read_text())
    by_id = {feature["id"]: feature for feature in matrix["features"]}

    for feature_id in (
        "OE-F01", "OE-F02", "OE-F03", "OE-F04", "OE-F05", "OE-F06", "OE-F07",
        "OE-F08", "OE-F09", "OE-F10", "OE-F11", "OE-F12", "OE-F13", "OE-F14",
    ):
        assert by_id[feature_id]["security_sensitive"] is True

    assert by_id["OE-F13"]["mutation_surface"] is True
    assert by_id["OE-F01"]["mutation_surface"] is False
    assert by_id["OE-F14"]["helper_coverage"] == "COVERED_BY_ACTION_CONSTANT_MAPPING"


def test_openelis_next_build_forbids_live_and_lab_data_scope() -> None:
    matrix = json.loads(MATRIX.read_text())
    forbidden = set(matrix["next_build"]["forbidden"])

    assert "live OpenELIS contact" in forbidden
    assert "REST or analyzer bridge API calls" in forbidden
    assert "OpenELIS user, group, or role mutation" in forbidden
    assert "sample, specimen, analysis, patient, result, or report data handling" in forbidden


def test_openelis_lane_readme_points_to_matrix_and_rejects_runtime_claim() -> None:
    readme = CONNECTOR_README.read_text()

    assert "source_mapped_helper_offline_tested" in readme
    assert "does not call OpenELIS" in readme
    assert "OPENELIS_SOURCE_SPEC_MATRIX.md" in readme
