# Research Federation IAM Connectors

Unofficial connector patterns and small implementation building blocks for
federated research infrastructure services.

The repository starts from a practical problem: decentralized research services
often need to consume federated identity signals consistently, even when every
target application has a different account, group, role, and provisioning model.

This is not a finished product and not an official HIFIS, Helmholtz, DFN, or
eduGAIN project. It is a practitioner-built implementation workspace for common
research-federation IAM patterns.

## Scope

The parent scope is broader than one application plugin. It covers reusable
patterns for:

- OpenID Connect service integration.
- Persistent research identity handling, especially stable federation-issued
  identifiers such as `voperson_id`.
- AARC-G069 style entitlement parsing.
- Helmholtz-first defaults with explicit configuration for other federation
  entitlement namespaces.
- Group, role, and project mapping for applications.
- Just-in-time provisioning where a target service supports it.
- Defensive handling of absent or variably released attributes.

## Connector Lanes

| Lane | Status | Purpose |
|---|---|---|
| `connectors/redmine` | local_runtime_tested | Redmine 6 OIDC login, durable subject, and AARC-G069 group sync in a synthetic Keycloak lab. |
| `connectors/jupyterhub` | local_runtime_tested | JupyterHub/OAuthenticator group and entitlement helper, proven in a synthetic Keycloak lab. |
| `connectors/posit` | proxy_header_helper_offline_tested | Posit Workbench proxied-auth header helper. Reusable proxy-header identity behavior is runtime-tested with a neutral echo app; no Posit compatibility claim. |
| `connectors/rshiny` | proxy_header_helper_offline_tested | Shiny Server `auth_proxy` header helper. Reusable proxy-header identity behavior is runtime-tested with a neutral echo app; no Shiny compatibility claim. |
| `connectors/ilias` | profile_access_plan_helper_offline_tested | Learning-platform profile and access-plan helper. |
| `connectors/efecte` | person_access_plan_helper_offline_tested | Service-management person/access-plan helper. |
| `connectors/endnote` | eligibility_helper_offline_tested | Research-tool/license eligibility helper. |
| `connectors/lims` | source_mapped_helper_offline_tested | Lab information management identity mapping; SENAITE source matrix and role-plan helper. |
| `connectors/lims/baobab` | source_mapped_helper_offline_tested | Baobab LIMS (Plone/Bika-family) source matrix and lab-role-plan helper. |
| `connectors/lims/openelis` | source_mapped_helper_offline_tested | OpenELIS Global 2 (Java/Spring LIS) source matrix and Spring-Security role-plan helper. |
| `connectors/lims/iskylims` | source_mapped_helper_offline_tested | iSkyLIMS (Django genomics LIMS) source matrix and Django-group role-plan helper. |
| `connectors/limesurvey` | local_runtime_tested | Survey platform administrator identity mapping, proven by importing a synthetic admin identity into LimeSurvey 6. |

The first tested layer is the common claim and entitlement parser under
`src/research_federation_iam/`. It defaults to Helmholtz AAI entitlement and
affiliation conventions because this repo starts from that practitioner context;
other federation namespaces must be configured explicitly. Application-specific
connectors should reuse that layer rather than each inventing entitlement
parsing again.

## Current Proof State

- Common claim parser: implemented and unit tested.
- JupyterHub helper lane: implemented and unit tested offline.
- Redmine lane: neutral generic scaffold is local-runtime tested against Redmine
  6 + synthetic Keycloak; source scaffold remains read-only provenance.
- Posit/Shiny lane: proxied-auth header mapping and config-snippet helpers are
  implemented and unit tested offline.
- LimeSurvey lane: administrator identity import and access-plan helper is
  implemented and unit tested offline, with survey-response content explicitly
  out of scope. The upstream `AuthHelmholtzAAI` PHP plugin source is also
  captured as a source scaffold and mapped into a source-backed feature matrix.
  LS-F04/LS-F05 entitlement matching and local group derivation are implemented
  as pure Python helpers.
- ILIAS lane: profile-field and access-plan helper is implemented and unit
  tested offline, with course-membership automation explicitly out of scope.
- Efecte lane: person/access-plan helper is implemented and unit tested
  offline, with ticket/request content explicitly out of scope.
- EndNote lane: affiliation and entitlement eligibility helper is implemented
  and unit tested offline, with provisioning explicitly out of scope.
- LIMS lane: SENAITE source matrix and role-plan helper are implemented and
  unit tested offline. No generic or runtime LIMS connector exists yet.
- Baobab LIMS lane: source-spec matrix (14 BB-Fnn features pinned to
  `BaobabLims/baobab.lims@78e2746`, GPL-3.0) and a conservative Bika-family
  lab-role-plan helper are implemented and unit tested offline. Plone/Bika-family
  sibling to SENAITE; no JSON API, user/group/role mutation, or lab data in scope.
- OpenELIS Global 2 lane: source-spec matrix (14 OE-Fnn features pinned to
  `DIGI-UW/OpenELIS-Global-2@8af0bf8`, MPL-2.0) and a Spring-Security role-plan
  helper are implemented and unit tested offline. No runtime, SAML/login flow, or
  clinical/patient/result data in scope.
- iSkyLIMS lane: source-spec matrix (14 IS-Fnn features pinned to
  `BU-ISCIII/iskylims@51dd187`, GPL-3.0) and a Django-group role-plan helper are
  implemented and unit tested offline. Only the two Django groups actually defined
  in source (`WetlabManager`, `ServiceManager`) are modeled — none invented. No
  runtime, REST API, Django user/group/role mutation, or wet-lab/dry-lab/clinic
  sample/sequencing/patient data in scope.
- Application connector packages: not production-ready.
- Live target validation: not performed.
- Public GitHub publication: shareability hard gates are satisfied and the
  sanitized public mirror is published at
  <https://github.com/pradintegrsso/research-federation-iam-connectors>.
- RFIC-LAB-01 Keycloak + JupyterHub: local-runtime smoke passed with a synthetic
  Keycloak realm, JupyterHub/OAuthenticator config, and RFIC claim/group mapping.
  This is local-runtime validation only, not production validation.
- RFIC-LAB-02 SimpleSAMLphp attribute release: local-runtime smoke passed across
  six synthetic personas; SAML attributes map into the RFIC claim contract.
- RFIC-LAB-03 Redmine OIDC: local-runtime smoke passed with Redmine 6,
  PostgreSQL 16, and synthetic Keycloak; proof includes session establishment,
  durable subject persistence, and `fed-*` group sync.
- RFIC-LAB-04 LimeSurvey admin identity: local-runtime smoke passed with
  LimeSurvey 6 + MariaDB; proof includes native administrator import and live
  `lime_users` verification, with survey-response and password-transport
  boundaries held.
- RFIC-LAB-05 reusable proxy-header identity: local-runtime smoke passed with a
  generic gateway and neutral echo upstream; proof includes stable subject
  headers, deterministic attribute/group mapping, inbound spoof stripping,
  fail-closed behavior, and no password/token/session-cookie persistence. This
  does not claim Posit, Shiny, or Jupyter product compatibility.
- RFIC-LAB-06 SATOSA SAML→OIDC federation proxy: local-runtime smoke passed,
  reproduced twice from a clean rebuild. Reuses the LAB-02 SimpleSAMLphp IdP
  unchanged as the upstream SAML source, adds a pinned-digest SATOSA proxy
  (SAML2 backend + OpenID Connect frontend), and drives a synthetic downstream
  OIDC client through all six synthetic personas. Proves the claim contract is
  transport-agnostic across a real SAML→OIDC translation, not just a single
  protocol endpoint. No federation membership, production proxy readiness, or
  trust-framework certification is claimed.

See [docs/SATOSA_SHIBBOLETH_TROUBLESHOOTING.md](docs/SATOSA_SHIBBOLETH_TROUBLESHOOTING.md)
for a symptom → cause → fix guide to the attribute-mediation and IdP-config issues
found while running SATOSA in front of SimpleSAMLphp (LAB-06) and Shibboleth
(LAB-06b) — local-runtime findings only, not production deployment guidance.

See [docs/SHAREABILITY_THRESHOLD.md](docs/SHAREABILITY_THRESHOLD.md) for the
public-release boundary and non-affiliation posture.

See [ROADMAP.md](ROADMAP.md) for the planned path from offline helper tests to
local-runtime IdP and connector validation.

## Federation Trust, Security & Citation

- **Federation alignment**: how these helpers relate to AARC-G069, REFEDS R&S,
  Sirtfi, and the REFEDS Data Protection Code of Conduct 2.0 —
  [docs/FEDERATION_TRUST_ALIGNMENT.md](docs/FEDERATION_TRUST_ALIGNMENT.md).
- **AARC-G069 conformance**: the entitlement parser is exercised against verbatim
  example URNs from the public MIT reference implementation
  [KIT-SCC/AarcEntitlement](https://github.com/KIT-SCC/AarcEntitlement) —
  [docs/matrices/aarc_g069_conformance.json](docs/matrices/aarc_g069_conformance.json)
  + `tests/test_aarc_g069_conformance.py`.
- **Security disclosure**: [SECURITY.md](SECURITY.md) (private reporting; this is a
  disclosure policy, not a certification).
- **Citation**: [CITATION.cff](CITATION.cff) (license present; Zenodo DOI added
  after first public tagged release).

This repository is unofficial and not affiliated with AARC, GÉANT, eduGAIN,
REFEDS, HIFIS, or Helmholtz — see [DISCLAIMER.md](DISCLAIMER.md).

## License

This project's original work is licensed under the **Apache License 2.0** — see
[LICENSE](LICENSE). Apache-2.0 was chosen so the helpers can be embedded across
GPL, MPL, and proprietary research infrastructure, and for its explicit patent
grant (valuable for identity code).

Vendored / source-mapped upstream material retains its **own** upstream license
and is **not** covered by Apache-2.0 — see [NOTICE](NOTICE) (Redmine plugin
scaffold; the LimeSurvey `AuthHelmholtzAAI` upstream source). The LIMS and other
source-spec matrices only *describe* public upstream projects under their licenses;
no upstream source is vendored for them.

Before adding another connector lane, check
[docs/CONNECTOR_SOURCE_INVENTORY_2026-06-20.md](docs/CONNECTOR_SOURCE_INVENTORY_2026-06-20.md)
so prior local or upstream implementations are captured before new helper code
is written.

## Quick Start

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e ".[dev]"
bash validate.sh
```

For a real JupyterHub/OAuthenticator runtime environment, install the optional
runtime extra instead of making it a base dependency:

```bash
python3 -m pip install -e ".[dev,jupyterhub]"
```

See [docs/JUPYTERHUB_OPTIONAL_RUNTIME.md](docs/JUPYTERHUB_OPTIONAL_RUNTIME.md).

## Source Corpus

This repo is derived from local implementation research in
an earlier offline implementation-research corpus, especially its OIDC, AARC-G069, Redmine, and
JupyterHub materials. That source corpus is not itself treated as a shipped
runtime.
