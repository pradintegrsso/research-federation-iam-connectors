# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs" / "matrices" / "iskylims_source_spec_matrix.json"
MATRIX_MD = ROOT / "docs" / "ISKYLIMS_SOURCE_SPEC_MATRIX.md"
CONNECTOR_README = ROOT / "connectors" / "lims" / "iskylims" / "README.md"


def test_iskylims_matrix_is_valid_and_pinned_to_public_source() -> None:
    matrix = json.loads(MATRIX.read_text())

    assert matrix["schema"] == "RFIC_ISKYLIMS_SOURCE_SPEC_MATRIX_V1"
    assert matrix["status"] == "SOURCE_BACKED_MATRIX"
    assert matrix["source"]["core_repo"] == "https://github.com/BU-ISCIII/iskylims"
    assert matrix["source"]["captured_head"] == "51dd187273a9180adae64a10b5c251795141c7d0"
    assert matrix["source"]["source_copied_into_repo"] is False
    assert len(matrix["features"]) == 14


def test_iskylims_matrix_feature_ids_are_unique_and_documented() -> None:
    matrix = json.loads(MATRIX.read_text())
    feature_ids = [feature["id"] for feature in matrix["features"]]
    md = MATRIX_MD.read_text()

    assert len(feature_ids) == len(set(feature_ids))
    for feature_id in feature_ids:
        assert feature_id in md


def test_iskylims_matrix_marks_sensitive_and_mutating_surfaces() -> None:
    matrix = json.loads(MATRIX.read_text())
    by_id = {feature["id"]: feature for feature in matrix["features"]}

    assert by_id["IS-F01"]["security_sensitive"] is True
    assert by_id["IS-F02"]["security_sensitive"] is True
    assert by_id["IS-F04"]["security_sensitive"] is True
    assert by_id["IS-F08"]["security_sensitive"] is True
    assert by_id["IS-F08"]["mutation_surface"] is True
    assert by_id["IS-F10"]["mutation_surface"] is True
    assert by_id["IS-F14"]["mutation_surface"] is True
    assert by_id["IS-F07"]["security_sensitive"] is False


def test_iskylims_next_build_forbids_live_and_lab_data_scope() -> None:
    matrix = json.loads(MATRIX.read_text())
    forbidden = set(matrix["next_build"]["forbidden"])

    assert "live iSkyLIMS contact" in forbidden
    assert "REST API calls" in forbidden
    assert "Django user, group, or role mutation" in forbidden
    assert "sample, library-prep, sequencing-run, project, resolution, result, or patient data handling" in forbidden


def test_iskylims_lane_readme_points_to_matrix_and_rejects_runtime_claim() -> None:
    readme = CONNECTOR_README.read_text()

    assert "source_mapped_helper_offline_tested" in readme
    assert "does not call iskylims" in readme
    assert "ISKYLIMS_SOURCE_SPEC_MATRIX.md" in readme
