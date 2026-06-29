# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs" / "matrices" / "baobab_source_spec_matrix.json"
MATRIX_MD = ROOT / "docs" / "BAOBAB_SOURCE_SPEC_MATRIX.md"
CONNECTOR_README = ROOT / "connectors" / "lims" / "baobab" / "README.md"


def test_baobab_matrix_is_valid_and_pinned_to_public_source() -> None:
    matrix = json.loads(MATRIX.read_text())

    assert matrix["schema"] == "RFIC_BAOBAB_SOURCE_SPEC_MATRIX_V1"
    assert matrix["status"] == "SOURCE_BACKED_MATRIX"
    assert matrix["source"]["core_repo"] == "https://github.com/BaobabLims/baobab.lims"
    assert matrix["source"]["captured_head"] == "78e27463bf20b22af14ea52de70d39c2f69551cb"
    assert matrix["source"]["license"] == "GPL-3.0-only"
    assert matrix["source"]["source_copied_into_repo"] is False
    assert len(matrix["features"]) == 14


def test_baobab_matrix_feature_ids_are_unique_and_documented() -> None:
    matrix = json.loads(MATRIX.read_text())
    feature_ids = [feature["id"] for feature in matrix["features"]]
    md = MATRIX_MD.read_text()

    assert len(feature_ids) == len(set(feature_ids))
    for feature_id in feature_ids:
        assert feature_id in md


def test_baobab_matrix_marks_sensitive_and_mutating_surfaces() -> None:
    matrix = json.loads(MATRIX.read_text())
    by_id = {feature["id"]: feature for feature in matrix["features"]}

    for feature_id in by_id:
        assert by_id[feature_id]["security_sensitive"] is True

    assert by_id["BB-F04"]["mutation_surface"] is True
    assert by_id["BB-F05"]["mutation_surface"] is True
    assert by_id["BB-F06"]["mutation_surface"] is True
    assert by_id["BB-F07"]["mutation_surface"] is True
    assert by_id["BB-F10"]["mutation_surface"] is True
    assert by_id["BB-F13"]["mutation_surface"] is True
    assert by_id["BB-F01"]["mutation_surface"] is False
    assert by_id["BB-F08"]["helper_coverage"] == "NOT_COVERED"


def test_baobab_next_build_forbids_live_and_lab_data_scope() -> None:
    matrix = json.loads(MATRIX.read_text())
    forbidden = set(matrix["next_build"]["forbidden"])

    assert "live Baobab contact" in forbidden
    assert "Bika JSON API calls" in forbidden
    assert "Plone user, group, or role mutation" in forbidden
    assert (
        "biospecimen, sample, subject, storage, kit, inventory order, shipment, or audit-log data handling"
        in forbidden
    )


def test_baobab_lane_readme_points_to_matrix_and_rejects_runtime_claim() -> None:
    readme = CONNECTOR_README.read_text()

    assert "source_mapped_helper_offline_tested" in readme
    assert "does not call baobab" in readme
    assert "BAOBAB_SOURCE_SPEC_MATRIX.md" in readme
