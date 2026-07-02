# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Focused tests for the LimeSurvey 6 native admin-user import serializer.

Covers the RFIC-LAB-04 finding: ``render_admin_user_import_csv`` emits the
documented five-field subset, while LimeSurvey 6's native import expects the
fuller export column layout. ``render_admin_user_import_csv_native`` emits that
layout. The legacy subset serializer is intentionally left unchanged; its
backward-compatibility pin lives in ``tests/test_limesurvey.py`` and must stay
green (re-asserted here too).

Tests parse the rendered CSV back with ``csv.reader`` (round-trip) rather than
byte-asserting quotes, so untrusted federation-claim values that contain the
delimiter/quote/newline are proven not to corrupt the row shape.
"""
from __future__ import annotations

import csv
import io
from typing import Dict, List

from research_federation_iam.limesurvey import (
    LIMESURVEY_NATIVE_IMPORT_COLUMNS,
    LIMESURVEY_NATIVE_STRUCTURAL_DEFAULTS,
    LimeSurveyAdminUser,
    assert_no_survey_response_fields,
    build_admin_user,
    render_admin_user_import_csv,
    render_admin_user_import_csv_native,
)


NATIVE_HEADER = (
    "uid;users_name;password;full_name;parent_id;email;htmleditormode;"
    "templateeditormode;questionselectormode;one_time_pw;dateformat;last_login;"
    "created;modified;validation_key;validation_key_expiration;"
    "last_forgot_email_password;expires;user_status;lang"
)

# The exact synthetic persona proven in the RFIC-LAB-04 runtime receipt.
LAB04_PERSONA = {
    "voperson_id": "frieda-admin@login.helmholtz.de",
    "sub": "frieda-admin@login.helmholtz.de",
    "preferred_username": "frieda-admin",
    "email": "frieda-admin@example.org",
    "name": "Frieda Admin",
    "given_name": "Frieda",
    "family_name": "Admin",
}


def _parse_rows(rendered: str) -> List[Dict[str, str]]:
    reader = csv.reader(io.StringIO(rendered), delimiter=";")
    rows = list(reader)
    header = rows[0]
    return [dict(zip(header, row)) for row in rows[1:]]


def test_native_header_is_the_full_limesurvey6_layout() -> None:
    user = build_admin_user(LAB04_PERSONA, lang="en")
    rendered = render_admin_user_import_csv_native([user])

    assert rendered.splitlines()[0] == NATIVE_HEADER
    assert list(LIMESURVEY_NATIVE_IMPORT_COLUMNS) == NATIVE_HEADER.split(";")
    assert len(LIMESURVEY_NATIVE_IMPORT_COLUMNS) == 20


def test_native_preserves_identity_values_from_lab04_persona() -> None:
    user = build_admin_user(LAB04_PERSONA, lang="en")
    (row,) = _parse_rows(render_admin_user_import_csv_native([user]))

    assert row["users_name"] == "frieda-admin"
    assert row["full_name"] == "Frieda Admin"
    assert row["email"] == "frieda-admin@example.org"
    assert row["lang"] == "en"


def test_native_structural_defaults_match_runtime_proven_literals() -> None:
    user = build_admin_user(LAB04_PERSONA, lang="en")
    (row,) = _parse_rows(render_admin_user_import_csv_native([user]))

    assert row["parent_id"] == "1"
    assert row["htmleditormode"] == "default"
    assert row["templateeditormode"] == "default"
    assert row["questionselectormode"] == "default"
    assert row["dateformat"] == "1"
    assert row["user_status"] == "1"
    # The module constant is the single source of truth for these literals.
    for column, value in LIMESURVEY_NATIVE_STRUCTURAL_DEFAULTS.items():
        assert row[column] == value


def test_native_forces_secret_and_lifecycle_columns_empty_even_when_poisoned() -> None:
    # A record that (illegitimately) carries a password and a uid must never
    # transport them: the serializer forces those columns empty by construction.
    poisoned = LimeSurveyAdminUser(
        users_name="mallory",
        full_name="Mallory Poison",
        email="mallory@example.org",
        lang="en",
        password="s3cr3t-should-not-appear",
        uid=999,
    )
    (row,) = _parse_rows(render_admin_user_import_csv_native([poisoned]))

    for column in (
        "uid",
        "password",
        "one_time_pw",
        "validation_key",
        "validation_key_expiration",
        "last_forgot_email_password",
        "last_login",
        "created",
        "modified",
        "expires",
    ):
        assert row[column] == ""


def test_native_emits_no_secret_material_in_values() -> None:
    poisoned = LimeSurveyAdminUser(
        users_name="mallory",
        full_name="Mallory Poison",
        email="mallory@example.org",
        lang="en",
        password="s3cr3t-should-not-appear",
        uid=999,
    )
    (row,) = _parse_rows(render_admin_user_import_csv_native([poisoned]))
    blob = " ".join(row.values()).lower()

    assert "s3cr3t-should-not-appear" not in blob
    for forbidden in ("password", "token", "secret", "cookie", "authorization", "set-cookie"):
        assert forbidden not in blob


def test_native_columns_pass_survey_response_guard() -> None:
    # None of the native columns collide with the survey-response forbidden set.
    assert_no_survey_response_fields(LIMESURVEY_NATIVE_IMPORT_COLUMNS)


def test_native_serializer_is_injection_safe_for_untrusted_claims() -> None:
    # full_name / users_name / email are federation-claim-derived (untrusted).
    # Values containing the delimiter, a quote, or a newline must NOT corrupt the
    # row shape or bleed into adjacent columns -- csv.writer quotes/escapes them,
    # and csv.reader round-trips them back verbatim.
    hostile = LimeSurveyAdminUser(
        users_name="ev;il",
        full_name='Eve "the; injector"\nsecond line',
        email="eve;drop@example.org",
        lang="en",
    )
    rendered = render_admin_user_import_csv_native([hostile])
    (row,) = _parse_rows(rendered)

    assert len(row) == 20
    assert row["users_name"] == "ev;il"
    assert row["full_name"] == 'Eve "the; injector"\nsecond line'
    assert row["email"] == "eve;drop@example.org"
    # No structural column was shifted or overwritten by the injected delimiters.
    assert row["parent_id"] == "1"
    assert row["user_status"] == "1"
    assert row["password"] == ""


def test_native_empty_user_list_emits_header_only() -> None:
    rendered = render_admin_user_import_csv_native([])

    assert rendered.splitlines() == [NATIVE_HEADER]
    assert _parse_rows(rendered) == []


def test_as_native_import_record_shape_is_all_string_20_keys() -> None:
    user = build_admin_user(LAB04_PERSONA, lang="en")
    record = user.as_native_import_record()

    assert set(record) == set(LIMESURVEY_NATIVE_IMPORT_COLUMNS)
    assert len(record) == 20
    assert all(isinstance(value, str) for value in record.values())
    assert record["uid"] == ""
    assert record["password"] == ""


def test_legacy_subset_serializer_is_unchanged() -> None:
    # The documented five-field subset serializer is the backward-compat contract
    # and MUST stay byte-identical (its primary pin is in tests/test_limesurvey.py).
    user = build_admin_user(LAB04_PERSONA, lang="en")
    legacy = render_admin_user_import_csv([user])

    assert legacy.splitlines()[0] == "uid;users_name;full_name;email;lang;password"
    # The native header is a strictly different (fuller) layout.
    native_header = render_admin_user_import_csv_native([user]).splitlines()[0]
    assert native_header != legacy.splitlines()[0]
    assert native_header == NATIVE_HEADER
