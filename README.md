# Research Federation IAM Connectors

Unofficial, practical building blocks for consuming **federated research-identity
signals** in application connectors.

Research platforms often receive the same federation signals — a durable subject
identifier, affiliation, AARC-G069 entitlements, and profile attributes — but
every service maps them differently into local users, groups, roles, and access
plans. This repository provides small, tested helpers and local-runtime labs for
those mappings.

It is **not** an official HIFIS, Helmholtz, DFN, eduGAIN, REFEDS, GÉANT, or AARC
project, it claims **no production validation**, and it is licensed under
**Apache-2.0**. See [DISCLAIMER.md](DISCLAIMER.md).

## Start here

1. **Common parser** — `src/research_federation_iam/` normalizes federation
   claims and AARC-G069 entitlements. It is the first tested layer; every
   connector reuses it rather than re-inventing entitlement parsing. Defaults are
   Helmholtz-first (this repo's practitioner context); other federation
   namespaces must be configured explicitly.
2. **A runtime-proven lane** — Redmine, JupyterHub, LimeSurvey, or the
   SATOSA SAML→OIDC federation proxy (see the table below).
3. **Run it** — `bash validate.sh` (see [Quick start](#quick-start)).

## Proof state at a glance

Each lane states its highest honest proof level. `local-runtime tested` means a
synthetic, containerized end-to-end run; it is **not** production validation.

| Lane | Proof state | What it does |
|---|---|---|
| Common parser (`src/research_federation_iam/`) | offline unit-tested | Claim + AARC-G069 entitlement normalization; the shared layer every connector reuses. |
| Redmine OIDC | local-runtime tested (LAB-03) | Redmine 6 OIDC login, durable subject, and `fed-*` group sync in a synthetic Keycloak lab. |
| JupyterHub | local-runtime tested (LAB-01) | OAuthenticator username/group/entitlement helper in a synthetic Keycloak lab. |
| LimeSurvey | local-runtime tested (LAB-04) | Administrator-identity import into LimeSurvey 6. **v0.7.0** adds a native LimeSurvey 6 import serializer (`render_admin_user_import_csv_native`) emitting the fuller native column layout. Survey-response content is out of scope. |
| Reusable proxy-header identity (Posit Workbench / R Shiny) | local-runtime tested (LAB-05) | Generic proxy-header identity behavior proven against a neutral echo upstream. No Posit/Shiny/Jupyter product-compatibility claim. |
| SATOSA SAML→OIDC federation proxy | local-runtime tested (LAB-06 / 06b) | Claim survival through a real SATOSA proxy against a SimpleSAMLphp IdP (06) and a real Shibboleth IdP 5.x (06b). |
| ILIAS / Efecte / EndNote | offline helper tested | Profile / person / eligibility access-plan helpers. Course-membership automation, ticket/request content, and license provisioning are respectively out of scope. |
| LIMS: SENAITE / Baobab / OpenELIS / iSkyLIMS | source-mapped (offline) | Source-spec matrices + role-plan helpers pinned to public upstream commits. No runtime, no JSON/REST API, no user/group/role mutation, no lab/clinical data — see [docs/LIMS_RUNTIME_DISCIPLINE_MATRIX.md](docs/LIMS_RUNTIME_DISCIPLINE_MATRIX.md). |

## Local-runtime labs

Seven local-runtime labs prove the claim contract end-to-end, each reproducible
from a clean container rebuild with synthetic personas only:

1. **LAB-01** — Keycloak + JupyterHub (OIDC).
2. **LAB-02** — SimpleSAMLphp SAML attribute release (six synthetic personas into
   the RFIC claim contract).
3. **LAB-03** — Redmine 6 OIDC (session, durable subject, `fed-*` group sync).
4. **LAB-04** — LimeSurvey 6 admin identity (native import + live `lime_users`
   verification; survey-response and password-transport boundaries held).
5. **LAB-05** — reusable proxy-header identity (stable subject headers, spoof
   stripping, fail-closed, no password/token/cookie).
6. **LAB-06** — SATOSA SAML→OIDC federation proxy, **SimpleSAMLphp** upstream.
7. **LAB-06b** — the same SATOSA proxy against a real **Shibboleth Identity
   Provider 5.x** upstream, showing the claim contract survives a second, heavier,
   JVM-based IdP with only a retargeted metadata URL and BASE change.

The labs use `*.localtest.me` names, which public DNS answers with `127.0.0.1`. Some
routers and company resolvers block such answers. If a lab's name does not resolve,
add it to your hosts file with the address `127.0.0.1`.

All are **local-runtime validation only**. The
[v0.8.0 receipt](labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md) lists the versions that
ran. See also [ROADMAP.md](ROADMAP.md), and
[docs/SATOSA_SHIBBOLETH_TROUBLESHOOTING.md](docs/SATOSA_SHIBBOLETH_TROUBLESHOOTING.md)
for a symptom → cause → fix guide to the SATOSA/Shibboleth attribute-mediation and
IdP-config findings (local-runtime findings only, not production deployment
guidance).

## What is not claimed

- **Not a finished product**, and not an official AARC / GÉANT / eduGAIN / REFEDS
  / HIFIS / Helmholtz / DFN project.
- **No production validation** of any target service (Redmine, LimeSurvey,
  JupyterHub, Posit, Shiny, SATOSA, Shibboleth, SimpleSAMLphp, or any LIMS), and
  no production readiness for the application connectors.
- **No federation membership** and **no trust-framework certification**
  (Sirtfi / REFEDS R&S / REFEDS CoCo).
- **No live target contact** — zero external API calls; no live OIDC/SAML/LDAP
  exchange or token introspection anywhere in the helpers or tests.
- **No product-compatibility claim** for the proxy-header lane (the runtime
  upstream is a neutral echo app, not Posit/Shiny/Jupyter).
- **No LIMS runtime lab** — the four LIMS lanes are source-mapped only; no JSON /
  REST API calls, no Plone/Django/Spring user/group/role mutation.
- **No data-plane handling** of survey-response, lab, sample, result, report,
  sequencing, specimen, biospecimen, clinical, patient, ticket/request, course, or
  license/notebook data — every connector enforces a named out-of-scope boundary.

## Federation trust, security & citation

- **Federation alignment**: how these helpers relate to AARC-G069, REFEDS R&S,
  Sirtfi, and the REFEDS Data Protection Code of Conduct 2.0 —
  [docs/FEDERATION_TRUST_ALIGNMENT.md](docs/FEDERATION_TRUST_ALIGNMENT.md).
- **AARC-G069 conformance**: the entitlement parser is exercised against verbatim
  example URNs from the public MIT reference implementation
  [KIT-SCC/AarcEntitlement](https://github.com/KIT-SCC/AarcEntitlement) —
  [docs/matrices/aarc_g069_conformance.json](docs/matrices/aarc_g069_conformance.json)
  + `tests/test_aarc_g069_conformance.py`.
- **Security disclosure**: [SECURITY.md](SECURITY.md) (private reporting; a
  disclosure policy, not a certification).
- **Citation**: [CITATION.cff](CITATION.cff) cites the stable Zenodo **concept
  DOI** [`10.5281/zenodo.21062249`](https://doi.org/10.5281/zenodo.21062249), which
  does not change across versions; each tagged public release is also archived
  under its own Zenodo version DOI.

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
source-spec matrices only *describe* public upstream projects under their
licenses; no upstream source is vendored for them.

Before adding another connector lane, check
[docs/CONNECTOR_SOURCE_INVENTORY_2026-06-20.md](docs/CONNECTOR_SOURCE_INVENTORY_2026-06-20.md)
so prior local or upstream implementations are captured before new helper code is
written.

## Quick start

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip   # needs pip 21.3 or newer
python3 -m pip install -e ".[dev]"
bash validate.sh
```

For a real JupyterHub/OAuthenticator runtime environment, install the optional
runtime extra instead of making it a base dependency:

```bash
python3 -m pip install -e ".[dev,jupyterhub]"
```

See [docs/JUPYTERHUB_OPTIONAL_RUNTIME.md](docs/JUPYTERHUB_OPTIONAL_RUNTIME.md).

## Source corpus

This repo is derived from local implementation research in
an earlier offline implementation-research corpus, especially its OIDC, AARC-G069, Redmine, and
JupyterHub materials. That source corpus is not itself treated as a shipped
runtime.
