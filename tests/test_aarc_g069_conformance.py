# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""AARC-G069 conformance: parse_entitlement against verbatim reference URNs.

The fixtures in docs/matrices/aarc_g069_conformance.json are quoted verbatim from
the public MIT reference implementation KIT-SCC/AarcEntitlement (captured_head
pinned in the JSON). This test executes this repo's parser against them so the
parser's AARC-G069 behaviour is an explicit, externally-grounded contract rather
than an assertion in prose.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from research_federation_iam.claims import parse_entitlement


ROOT = Path(__file__).resolve().parents[1]
CONFORMANCE = ROOT / "docs" / "matrices" / "aarc_g069_conformance.json"


def _load() -> dict:
    return json.loads(CONFORMANCE.read_text())


def test_conformance_fixture_is_pinned_to_public_reference() -> None:
    data = _load()
    assert data["schema"] == "RFIC_AARC_G069_CONFORMANCE_V1"
    assert data["status"] == "SOURCE_BACKED_CONFORMANCE"
    ref = data["reference_implementation"]
    assert ref["repo"] == "https://github.com/KIT-SCC/AarcEntitlement"
    assert ref["captured_head"] == "268cc8b37ad1c1072c9bfb95bb0c5356a75efea9"
    assert ref["source_copied_into_repo"] is False
    assert data["subject"]["default_namespace"] == "helmholtz.de"
    assert len(data["cases"]) >= 11


def test_conformance_case_ids_are_unique() -> None:
    data = _load()
    ids = [case["id"] for case in data["cases"]]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("case", _load()["cases"], ids=lambda c: c["id"])
def test_parse_entitlement_matches_reference_expectation(case: dict) -> None:
    parsed = parse_entitlement(case["input"], entitlement_namespace=case["namespace"])

    if not case["expect_match"]:
        assert parsed is None, "{id}: expected non-match for {input!r}".format(**case)
        return

    assert parsed is not None, "{id}: expected a match for {input!r}".format(**case)
    assert parsed.group_path == case["expect_group_path"], (
        "{id}: group_path".format(**case)
    )
    assert parsed.role == case["expect_role"], "{id}: role".format(**case)
    # Authority is everything after '#'; reference URNs all carry one on matches.
    assert parsed.authority == case["input"].split("#", 1)[1]


def test_namespace_isolation_default_rejects_other_namespace() -> None:
    # The same real URN matches under its own namespace and is rejected under the
    # default Helmholtz namespace -> proves entitlement_namespace configurability.
    urn = "urn:geant:h-df.de:group:aai-admin:role=admin#unity.helmholtz-data-federation.de"
    assert parse_entitlement(urn, entitlement_namespace="h-df.de") is not None
    assert parse_entitlement(urn) is None  # default namespace = helmholtz.de
