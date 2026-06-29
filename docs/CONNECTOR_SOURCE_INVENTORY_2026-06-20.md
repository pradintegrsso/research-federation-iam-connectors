# Connector Source Inventory — 2026-06-20

Status: `SOURCE_INVENTORY`

Purpose: prevent the repo from inventing connector lanes when a prior local or
upstream implementation already exists.

## Inventory Rule

Before materializing a connector lane beyond a placeholder, check:

1. local source corpus: a prior offline implementation-research corpus
2. local internal repo names and connector folders
3. Helmholtz Codebase / GitLab references
4. GitHub/public source references
5. current official product documentation where the connector depends on a
   target platform API

If a real source exists, capture/source-map it first. Build helpers only after
the source-backed behavior is understood.

## Findings

| Service | Local Corpus Signal | Upstream/Public Source Signal | Current RFIC State | Decision |
|---|---|---|---|---|
| Redmine | Strong: architecture spec + emitted plugin bundle | Public Redmine OIDC ecosystem references exist in corpus | Source scaffold extracted and checked | Source-backed. Do not genericize until public-boundary/license posture is decided. |
| JupyterHub | Strong: architecture spec + JupyterHub 5/OAuthenticator research | Official OAuthenticator docs verified earlier | Helper implemented and checked | Source/doc-backed. Next step is optional packaging decision, not fresh invention. |
| LimeSurvey | Strong: prior context names `AuthHelmholtzAAI` | Public Helmholtz Codebase repo accessible and captured | Upstream source scaffold + matrix + LS-F04/LS-F05 helper | Highest-value lane after Redmine/JupyterHub because it has real implementation evidence. |
| Posit / RStudio | No HIFIS-specific source found in scoped search | Product docs support proxied-auth pattern | Proxy-header helper implemented | Keep as generic helper until a concrete deployment/repo appears. |
| R Shiny | No HIFIS-specific source found in scoped search | Product docs support `auth_proxy` pattern | Proxy-header helper implemented | Keep as generic helper until a concrete deployment/repo appears. |
| ILIAS | No HIFIS-specific source found in scoped search | Public search did not reveal a HIFIS OIDC repo | Profile/access-plan helper implemented | Keep conservative; do not claim runtime connector. |
| Efecte | No HIFIS-specific source found in scoped search | Public search did not reveal a HIFIS OIDC repo | Person/access-plan helper implemented | Keep conservative; do not claim API/runtime connector. |
| EndNote | No HIFIS-specific source found in scoped search | Public search did not reveal a HIFIS OIDC repo | Eligibility helper implemented | Keep as license/access eligibility helper only. |
| LIMS | No HIFIS-specific source found in scoped search | Public GitHub scan found real open-source LIMS families: SENAITE, Baobab, iSkyLIMS, OpenELIS Global 2, Bika/Ingwe | SENAITE + Baobab + OpenELIS source-backed matrices materialized | Unparked. SENAITE (`senaite.core@039c7e7`), Baobab (`BaobabLims/baobab.lims@78e2746`, GPL-3.0), OpenELIS Global 2 (`DIGI-UW/OpenELIS-Global-2@8af0bf8`, MPL-2.0), and iSkyLIMS (`BU-ISCIII/iskylims@51dd187`, GPL-3.0, Django) are all source-mapped offline across three platform families (Plone/Bika, Java/Spring, Django). Do not build generic LIMS. |

## High-Value Connector Order

1. **LimeSurvey** — real upstream plugin exists and is captured. Best next work:
   source-backed alignment and documentation, not new generic code.
2. **Redmine** — source scaffold exists, but genericization needs a public-boundary
   and license decision.
3. **JupyterHub** — helper exists; next decision is packaging vs dependency-free
   helper.
4. **Posit / R Shiny** — useful generic proxied-auth helpers, but no source-backed
   HIFIS implementation found.
5. **LIMS / SENAITE** — concrete open-source LIMS target now identified. Best
   next work is a SENAITE source-scan and feature/spec matrix, not generic code.
6. **ILIAS / Efecte / EndNote** — useful planning helpers only; keep non-runtime.

## LIMS Candidate Scan

The LIMS lane was initially parked because no HIFIS-specific implementation was
found. A public source scan on 2026-06-20 changed the decision surface:

- SENAITE: active open-source LIMS family with visible users, roles,
  permissions, local roles, JSON API, client/contact access, and workflow
  permission surfaces.
- Baobab LIMS: biobank-focused Plone/Bika-derived LIMS with client contacts,
  user roles, JSON API routes, and sample-lifecycle emphasis.
- iSkyLIMS: Django-based genomics LIMS with user/group/profile and wet-lab /
  dry-lab workflow surfaces.
- OpenELIS Global 2: active public-health/clinical LIS with Spring Security,
  SAML/logout handling, role-gated frontend routes, PreAuthorize checks, and
  system-user audit surfaces.
- Bika/Ingwe: relevant SENAITE-family context.

Decision: target SENAITE first because it is general enough for research
institutions and exposes the clearest IAM/governance surfaces for this repo.

Update 2026-06-20 (later pass): SENAITE, Baobab, and OpenELIS Global 2 are now
all source-mapped offline against pinned public commits. Baobab confirmed the
Plone/Bika-family comparison target (same role/permission/local-role shape as
SENAITE). OpenELIS Global 2 added a distinct Java/Spring-Security target with its
own role/authority vocabulary, password policy, and permission-module surfaces.
Every cited source path was independently re-confirmed to resolve at the pinned
commit before authoring. iSkyLIMS (`BU-ISCIII/iskylims@51dd187`, Django) is now
also source-mapped — the third platform family after Plone/Bika and Java/Spring.
Its real authorization vocabulary is only two Django groups (`WetlabManager`,
`ServiceManager`), confirmed in `conf/first_install_tables.json` + the per-app
`config.py` constants; no role vocabulary was invented to pad the matrix. The
four mapped LIMS targets now span the three dominant open-source LIMS platform
families; a fifth target should only be added if it brings a distinct IAM shape.

Detailed scan:
`docs/LIMS_PRODUCT_CANDIDATE_SCAN_2026-06-20.md`

## Non-Claims

- This inventory does not prove that no private implementation exists.
- This inventory does not authorize public publication.
- This inventory does not promote any helper to production-ready connector.
- Search was scoped to local internal/HIFIS corpus plus public web/GitHub/Codebase
  signals available during this session.
