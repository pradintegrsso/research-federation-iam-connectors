# Federation Trust & Compliance Alignment

Status: `ALIGNMENT_STATEMENT` — documentation of how this repository's helpers
relate to research-federation trust frameworks. It is not a certification and
not a statement of membership in any federation.

This repository is an **unofficial, offline helper layer** (see
[`../DISCLAIMER.md`](../DISCLAIMER.md)). It does not run an Identity Provider or a
Service Provider. The alignments below describe how a downstream deployer who
embeds these helpers can stay consistent with the relevant frameworks — and where
this repo deliberately stops.

## 1. AARC-G069 — group membership and role entitlements

- Spec: [AARC-G069](https://aarc-community.org/guidelines/aarc-g069/) —
  *Guidelines for expressing group membership and role information*.
- Canonical syntax:
  `urn:geant:<NAMESPACE>:group:<GROUP>[:<SUBGROUP>...][:role=<ROLE>]#<AUTHORITY>`
- This repo's common parser (`research_federation_iam.claims.parse_entitlement`)
  consumes this form. The parser is **Helmholtz-first by default**
  (`helmholtz.de`) and accepts any other GÉANT/AARC namespace explicitly through
  `entitlement_namespace`.
- **Executable conformance**: the parser is exercised against verbatim example
  URNs from the public MIT reference implementation
  [KIT-SCC/AarcEntitlement](https://github.com/KIT-SCC/AarcEntitlement)
  (`master@268cc8b`) — see
  [`matrices/aarc_g069_conformance.json`](matrices/aarc_g069_conformance.json) and
  `tests/test_aarc_g069_conformance.py`. Documented behaviours and conservative
  boundaries (authority-required, sub-namespace handling, namespace isolation,
  percent-encoding kept verbatim) are recorded there, not asserted in prose.

## 2. REFEDS Research & Scholarship (R&S) — minimal attribute bundle

The [REFEDS R&S entity category](https://refeds.org/category/research-and-scholarship)
defines a baseline attribute bundle that research IdPs and SPs agree to exchange.
This repo's [Identity Claim Contract](IDENTITY_CLAIM_CONTRACT.md) maps onto it:

| R&S baseline concept | OIDC/claim consumed here | Handling |
|---|---|---|
| Persistent, non-reassigned identifier | `voperson_id` (fallback `sub`) | durable subject key; **fail-closed** if absent |
| Person name | `display_name` / `name` / `given_name`+`family_name` | nullable |
| Email | `email` | nullable; connector decides whether the target app requires it |
| Affiliation | `eduperson_scoped_affiliation` | defaulted (overridable/disable-able per deployer) |
| Entitlements | `entitlements` / `eduperson_entitlement` | AARC-G069 parsed; non-matching URNs ignored |

The persistent-identifier choice (`voperson_id` over email or
`eduPersonPrincipalName`) follows the REFEDS recommendation to anchor account
linking on a stable, non-reassignable identifier.

## 3. Sirtfi — security incident response (deployer posture)

[Sirtfi](https://wiki.refeds.org/display/SIRTFI/Sirtfi+Metadata+Aggregates) is the
federation security-incident trust framework. This repo ships no running service,
so it cannot itself assert Sirtfi. A deployer embedding these helpers in a real SP
**should**:

- publish a security incident contact in federation metadata,
- be able to receive and respond to incident notifications,
- have a documented disclosure path (this repo provides one for the code itself in
  [`../SECURITY.md`](../SECURITY.md)).

## 4. Data protection — REFEDS Data Protection Code of Conduct 2.0

Note: the GÉANT Data Protection Code of Conduct **1.0 was deprecated on
2026-01-01**. Current guidance is the
[REFEDS Data Protection Code of Conduct 2.0](https://refeds.org/a/2805); deployers
should also support `mdui:PrivacyStatementURL` in metadata.

Data minimisation is a first-class design property here: raw federation claims are
normalised into the smallest connector-safe shape, and each connector should
consume only the claims it needs. Per-connector minimal claim declaration:

| Connector | Minimum durable claim | Optional claims consumed | Never consumed |
|---|---|---|---|
| Common parser | `voperson_id`/`sub` | name, email, affiliation, entitlements | — |
| JupyterHub | subject + entitlements | username, email | content/runtime data |
| Redmine (scaffold) | subject + entitlements | name, email | issue/project content |
| LimeSurvey | subject + entitlements | name, email | survey-response data |
| ILIAS / Efecte / EndNote | subject + entitlements | name, email, affiliation | course/ticket/license content |
| LIMS (SENAITE / Baobab / OpenELIS / iSkyLIMS) | subject + entitlements | name, email | all lab / clinical / patient / result data |

This is the same boundary expressed in each connector's source-spec matrix
(`*_SOURCE_SPEC_MATRIX.md`): a federation entitlement may at most produce an
**access-plan proposal**; it never proves effective access and never crosses into
the target system's data plane.

## Non-Claims

- Not a certified OpenID Connect / SAML relying party or identity provider.
- Not a member of, endorsed by, or affiliated with AARC, GÉANT, eduGAIN, REFEDS,
  HIFIS, Helmholtz, KIT, or any federation operator.
- Not a substitute for a deployer's own R&S / Sirtfi / Code of Conduct registration
  and local data-protection review.
- Alignment statements describe intent and design; they are not attestations of
  compliance for any deployment.
