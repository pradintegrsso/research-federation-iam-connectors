# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""EndNote / research-tool access eligibility helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from .claims import Entitlement, normalize_claims


class EndNoteProvisioningOutOfScope(ValueError):
    """Raised when a caller asks this helper to provision accounts/licenses."""


@dataclass(frozen=True)
class EndNoteEligibilityRule:
    """Eligibility rule based on affiliation and/or entitlement evidence."""

    rule_id: str
    required_affiliations: tuple[str, ...] = ()
    required_entitlement_groups: tuple[str, ...] = ()
    allow_if_any: bool = True


@dataclass(frozen=True)
class EndNoteEligibilityDecision:
    """A proof-bounded EndNote access eligibility decision."""

    username: str
    email: str | None
    eligible: bool
    matched_rules: tuple[str, ...]
    matched_affiliations: tuple[str, ...]
    matched_entitlement_groups: tuple[str, ...]
    notes: tuple[str, ...]
    provisioning_in_scope: bool = False

    def assert_safe(self) -> None:
        if self.provisioning_in_scope:
            raise EndNoteProvisioningOutOfScope(
                "EndNote account, license, or download provisioning is outside this helper's scope"
            )


def evaluate_eligibility(
    user_info: Mapping[str, object],
    rules: Sequence[EndNoteEligibilityRule],
    *,
    provisioning_in_scope: bool = False,
) -> EndNoteEligibilityDecision:
    """Evaluate research-tool eligibility from federation claims."""

    claims = normalize_claims(user_info)
    entitlement_groups = {entitlement.group_path for entitlement in claims.entitlements}
    matched_rules = []
    matched_affiliations = set()
    matched_groups = set()

    for rule in rules:
        affiliation_matches = set(claims.affiliations) & set(rule.required_affiliations)
        group_matches = entitlement_groups & set(rule.required_entitlement_groups)
        rule_matched = _rule_matches(rule, affiliation_matches, group_matches)
        if rule_matched:
            matched_rules.append(rule.rule_id)
            matched_affiliations.update(affiliation_matches)
            matched_groups.update(group_matches)

    decision = EndNoteEligibilityDecision(
        username=claims.username,
        email=claims.email,
        eligible=bool(matched_rules),
        matched_rules=tuple(sorted(matched_rules)),
        matched_affiliations=tuple(sorted(matched_affiliations)),
        matched_entitlement_groups=tuple(sorted(matched_groups)),
        notes=_decision_notes(bool(matched_rules)),
        provisioning_in_scope=provisioning_in_scope,
    )
    decision.assert_safe()
    return decision


def center_entitlement_groups(entitlements: Iterable[Entitlement]) -> tuple[str, ...]:
    """Extract center-level group paths from parsed entitlements.

    This helper keeps the rule surface simple for license-access decisions where
    eligibility is often center/organization based rather than project-role
    based.
    """

    groups = {
        entitlement.group_path
        for entitlement in entitlements
        if ":" not in entitlement.group_path and not entitlement.role
    }
    return tuple(sorted(groups))


def _rule_matches(
    rule: EndNoteEligibilityRule,
    affiliation_matches: set[str],
    group_matches: set[str],
) -> bool:
    has_affiliation_condition = bool(rule.required_affiliations)
    has_group_condition = bool(rule.required_entitlement_groups)

    if not has_affiliation_condition and not has_group_condition:
        return False

    if rule.allow_if_any:
        return bool(affiliation_matches or group_matches)

    affiliation_ok = not has_affiliation_condition or bool(affiliation_matches)
    group_ok = not has_group_condition or bool(group_matches)
    return affiliation_ok and group_ok


def _decision_notes(eligible: bool) -> tuple[str, ...]:
    if eligible:
        return (
            "Eligibility is an access signal only; local license allocation remains a separate process.",
            "Do not infer software download, account creation, or license-server provisioning from this decision.",
        )
    return (
        "No configured affiliation or entitlement rule matched.",
        "Absence of eligibility evidence is not proof that the person must be denied; local review may still apply.",
    )
