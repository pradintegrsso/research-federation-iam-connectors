# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Bridge SimpleSAMLphp-style SAML attribute arrays into the RFIC claim contract.

SimpleSAMLphp returns attributes as ``Dict[str, List[str]]`` -- every attribute
value is an array, even single-valued ones (see the Service Provider QuickStart,
SSP-10/SSP-11). This bridge maps both URI-NameFormat OID attribute names and
their friendly names onto the claim keys consumed by
:func:`research_federation_iam.claims.normalize_claims`, while preserving array
shape for genuinely multi-valued attributes (entitlements, affiliations).

Boundary discipline:

- It performs no I/O and makes no live SAML, IdP, or federation contact. It is a
  pure transform tested against synthetic attribute dictionaries.
- It does **not** raise on a missing durable subject. The downstream claim parser
  owns the fail-closed decision (``MissingRequiredClaim``) so the SAML
  attribute-release boundary and the stable-identity-proof boundary stay
  separate. The receipt for any lab must say which layer performed the mapping.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

# URI NameFormat OID -> RFIC logical attribute. The IdP guide (SSP-05) recommends
# the SAML 2 interoperable URI NameFormat with ``core:AttributeMap``; a lab IdP
# may release either the OID form or the friendly name, so the bridge accepts
# both. These OIDs are the public eduPerson / voPerson / inetOrgPerson registry
# values -- no sovereign or institutional identifier is embedded here.
SAML_OID_TO_LOGICAL: Dict[str, str] = {
    "urn:oid:1.3.6.1.4.1.25178.4.1.6": "voperson_id",                  # voPersonID
    "urn:oid:1.3.6.1.4.1.5923.1.1.1.6": "eduperson_principal_name",    # eduPersonPrincipalName
    "urn:oid:0.9.2342.19200300.100.1.3": "mail",                       # mail
    "urn:oid:2.16.840.1.113730.3.1.241": "display_name",              # displayName
    "urn:oid:2.5.4.3": "cn",                                           # cn
    "urn:oid:1.3.6.1.4.1.5923.1.1.1.9": "eduperson_scoped_affiliation",
    "urn:oid:1.3.6.1.4.1.5923.1.1.1.7": "eduperson_entitlement",
    "urn:oid:1.3.6.1.4.1.5923.1.1.1.11": "eduperson_assurance",
}

# Friendly attribute names a lab IdP may emit instead of the OID form.
SAML_FRIENDLY_TO_LOGICAL: Dict[str, str] = {
    "voPersonID": "voperson_id",
    "voPersonId": "voperson_id",
    "eduPersonPrincipalName": "eduperson_principal_name",
    "mail": "mail",
    "email": "mail",
    "displayName": "display_name",
    "cn": "cn",
    "eduPersonScopedAffiliation": "eduperson_scoped_affiliation",
    "eduPersonEntitlement": "eduperson_entitlement",
    "eduPersonAssurance": "eduperson_assurance",
}

# Logical attributes that resolve a durable subject, in priority order. A
# persistent SAML NameID, when present, can be passed in under "persistent_id".
_SUBJECT_PRIORITY: Sequence[str] = ("voperson_id", "persistent_id", "eduperson_principal_name")


def _as_array(value: Any) -> List[str]:
    """Coerce a SAML attribute value into an array of strings.

    SimpleSAMLphp already returns arrays; this stays defensive for callers that
    pass a bare string for a single-valued attribute.
    """

    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, Mapping):
        # Not a SAML attribute shape; ignore rather than guess.
        return []
    if isinstance(value, Sequence):
        out: List[str] = []
        for item in value:
            if item is None:
                continue
            text = str(item)
            if text:
                out.append(text)
        return out
    return [str(value)]


def _logical_attributes(attributes: Mapping[str, Any]) -> Dict[str, List[str]]:
    """Fold OID-named and friendly-named SAML attributes into logical keys.

    Values for the same logical attribute released under both an OID and a
    friendly name are merged, de-duplicated while preserving first-seen order.
    """

    folded: Dict[str, List[str]] = {}
    for name, value in attributes.items():
        logical = SAML_OID_TO_LOGICAL.get(name) or SAML_FRIENDLY_TO_LOGICAL.get(name)
        if logical is None:
            # Unmapped attribute -- keep it under its own key so nothing is
            # silently dropped, but it will not feed the claim parser.
            logical = name
        bucket = folded.setdefault(logical, [])
        for item in _as_array(value):
            if item not in bucket:
                bucket.append(item)
    return folded


def saml_attributes_to_claims(
    attributes: Mapping[str, Any],
    *,
    persistent_name_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Convert SimpleSAMLphp attribute arrays into a ``normalize_claims`` input.

    Scalar identity claims (subject, email, display name) take the first array
    value; genuinely multi-valued claims (affiliation, entitlement, assurance)
    stay arrays so the claim parser sees every entitlement. A persistent SAML
    NameID may be supplied separately and is treated as a subject candidate.

    The returned mapping is a plain dict suitable for
    :func:`research_federation_iam.claims.normalize_claims`. It intentionally
    omits a durable subject when none was released, so the parser fails closed.
    """

    logical = _logical_attributes(attributes)
    if persistent_name_id:
        logical.setdefault("persistent_id", []).insert(0, persistent_name_id)

    def first(key: str) -> Optional[str]:
        values = logical.get(key) or []
        return values[0] if values else None

    claims: Dict[str, Any] = {}

    subject = None
    for candidate in _SUBJECT_PRIORITY:
        subject = first(candidate)
        if subject:
            claims["voperson_id"] = subject
            break

    email = first("mail")
    if email:
        claims["email"] = email

    display_name = first("display_name") or first("cn")
    if display_name:
        claims["display_name"] = display_name

    affiliations = logical.get("eduperson_scoped_affiliation") or []
    if affiliations:
        claims["eduperson_scoped_affiliation"] = list(affiliations)

    entitlements = logical.get("eduperson_entitlement") or []
    if entitlements:
        # The claim parser reads "eduperson_entitlement"; keep the array intact.
        claims["eduperson_entitlement"] = list(entitlements)

    assurance = logical.get("eduperson_assurance") or []
    if assurance:
        claims["eduperson_assurance"] = list(assurance)

    eppn = first("eduperson_principal_name")
    if eppn:
        claims["preferred_username"] = eppn

    return claims
