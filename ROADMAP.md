# Roadmap

This roadmap describes how the repository can move from offline helper code to
repeatable local-runtime validation while keeping the same boundary discipline as
the current release.

The goal is not to become a federation operator, an Identity Provider, or a
production deployment package. The goal is to make research-service IAM connector
patterns testable, explainable, and safe to reuse.

## Current Baseline

Current release state:

- Public repository published and tagged as `v0.1.0`.
- Common claim and AARC-G069 entitlement parser implemented.
- Connector helper lanes tested offline with synthetic claim dictionaries.
- RFIC-LAB-01 Keycloak + JupyterHub local-runtime smoke passed on 2026-06-30.
- RFIC-LAB-02 SimpleSAMLphp SAML attribute-release local-runtime smoke passed on
  2026-06-30 across six synthetic personas.
- RFIC-LAB-03 Redmine OIDC runtime lab passed on 2026-06-30. Runtime validation
  first surfaced a real Redmine 6 / Rails 7.2 defect (plugin middleware
  insertion after stack freeze), then the neutral plugin was reworked to a
  controller-owned authorization-code flow. Clean-volume smoke now proves login,
  durable subject, and `fed-*` AARC-G069 group sync in the local lab.
- RFIC-LAB-04 LimeSurvey admin-identity runtime passed on 2026-06-30: the RFIC
  `build_admin_user` identity record was imported into a real LimeSurvey 6 +
  MariaDB 11 and verified in the live `lime_users` table, survey-response and
  no-password boundaries held. Finding: the helper CSV serializer emits a field
  subset, not LimeSurvey 6's fuller native import column layout.
- RFIC-LAB-05 reusable reverse-proxy identity lane passed on 2026-06-30: a generic
  identity gateway (new `proxy_identity` helper) + a neutral echo upstream proves
  durable-subject → stable user header, deterministic email/name/groups/
  entitlements mapping, spoofed-inbound-header stripping, fail-closed on missing
  subject, AARC-G069 → group header, and no password/token/cookie. No product
  (Posit/Shiny/Jupyter) compatibility is claimed — the upstream is a neutral echo.
- JupyterHub, Redmine, Posit/Shiny, LimeSurvey, ILIAS, Efecte, EndNote, and four
  LIMS families are represented at source-mapped or helper level.
- RFIC-LAB-06 SATOSA SAML→OIDC federation-proxy lab (Phase 6a) passed on
  2026-07-01, reproduced twice from a clean local-runtime rebuild: the
  RFIC-LAB-02 SimpleSAMLphp IdP releases attributes through a real, pinned-digest
  SATOSA proxy to a synthetic OIDC client, across all six synthetic personas.
  Findings: pysaml2's bundled attribute-converter maps silently translate 4 of 5
  released SAML attributes to friendly names; the fifth (voPersonID, a
  REFEDS/AARC OID newer than those maps) needed a custom attribute-converter map
  because enabling "unknown attributes" alone is defeated by a second, unrelated
  library behavior (attribute names are split on `.` for nested-template
  support, and a raw OID is nothing but dots); the no-durable-subject persona's
  fail-closed is a proxy-level HTTP 500, not a clean OIDC denial redirect.
- No live IdP, SP, federation, or production target validation is claimed.
- Zenodo DOI exists after the `v0.4.0` public release: stable concept DOI
  `10.5281/zenodo.21062249`; latest version DOI `10.5281/zenodo.21069626`.

## Roadmap Principles

1. **Local runtime before production claims.** A self-hosted lab can prove real
   login and claim-mapping behavior without implying production readiness.
2. **OIDC and SAML both matter.** Research federation integrations commonly span
   both protocols; the repo should test both rather than overfitting to OIDC.
3. **Claims are evidence, not decoration.** The important result is not just
   successful login. The important result is whether durable subject, affiliation,
   entitlement, group, and role claims are released and mapped safely.
4. **Invisible boundaries must be named.** If an upstream IdP delegates to another
   IdP or a target service has local authorization that the federation cannot see,
   that limitation should be recorded explicitly.
5. **No data-plane expansion by accident.** Survey responses, tickets, course
   content, licenses, lab samples, clinical records, and results remain out of
   scope unless a future roadmap item explicitly introduces a safe synthetic data
   harness.
6. **Labs never gate the deterministic core.** The offline helper suite
   (`validate.sh`: pure Python, no network, fast and deterministic) stays the
   authoritative CI signal and must remain green independent of any lab. Runtime
   labs live under `labs/`, are opt-in (their own compose profile and their own
   separate, optional CI job), and a broken or drifted lab image must never fail
   the core build or block a release of the offline helpers. The lab surface is a
   different maintenance class than the core; it is firewalled accordingly.

## Target Proof States

| State | Meaning | Allowed claim |
|---|---|---|
| `offline_helper_tested` | Pure Python helpers tested with synthetic claim dictionaries. | Helper behavior is deterministic. |
| `source_scaffold_checked` | Source or scaffold shape checked without runtime deployment. | Implementation shape is mapped, not runtime-proven. |
| `local_runtime_tested` | A self-hosted IdP and target app were run from committed, pinned lab assets (compose + realm/config export + smoke script) that a third party can reproduce — not a one-off maintainer run. | Login and claim mapping reproducibly work in a controlled lab. |
| `public_federation_aligned` | Behavior is aligned to public federation specs and examples. | Alignment only; no federation membership or certification. |
| `production_validated` | Tested against a real production deployment with operator approval. | Not currently claimed by this repository. |

## Phase 1 — Keycloak + JupyterHub OIDC Lab

Purpose: prove the simplest end-to-end runtime path with a widely used IdP and a
target service that already has the strongest package-shaped helper.

Planned work:

- Add a `labs/keycloak-jupyterhub/` compose profile.
- Configure Keycloak realm, users, groups, and OIDC client.
- Release claims for durable subject, email, display name, affiliation, and
  AARC-G069-style entitlements.
- Run JupyterHub with GenericOAuthenticator or a minimal compatible local
  configuration.
- Add smoke tests for:
  - successful login,
  - durable subject extraction,
  - group and entitlement mapping,
  - missing durable subject fail-closed behavior,
  - missing entitlement valid-empty behavior.
- Write a lab receipt documenting what was proven and what remains unproven,
  including the exact pinned commands a third party runs to reproduce the result.

Expected result:

- JupyterHub lane can move from `materialized_helper_offline_tested` to
  `local_runtime_tested` for the Keycloak OIDC lab.

Non-claims:

- No production JupyterHub readiness.
- No real Helmholtz/HIFIS/DFN/eduGAIN validation.
- No assertion that Keycloak represents all research federation behavior.

## Phase 2 — SimpleSAMLphp Attribute-Release Lab

Purpose: test SAML attribute release and AARC-G069 entitlement handling without
depending on a production federation.

Planned work:

- Add a `labs/simplesamlphp-attribute-release/` profile.
- Configure synthetic users and SAML attributes:
  - persistent identifier,
  - email,
  - affiliation,
  - display name,
  - entitlement values.
- Add parser-level and integration-level tests that consume exported attribute
  assertions.
- Compare SAML attribute names to the repository claim contract.

Expected result:

- COMPLETE 2026-06-30: the common claim layer has `local_runtime_tested`
  evidence for SAML-shaped attribute release from a local SimpleSAMLphp IdP to a
  synthetic in-script SP client.

Non-claims:

- No certified SAML SP or IdP claim.
- No federation metadata registration.
- No Sirtfi or REFEDS compliance assertion.

## Phase 3 — Redmine Runtime Harness

Purpose: convert the Redmine lane from source scaffold to a neutral runtime
validation harness.

Planned work:

- Stand up a local Redmine container.
- Install or mount the neutral OIDC scaffold where feasible.
- Use Keycloak as the OIDC provider.
- Test:
  - OIDC callback handling,
  - state/nonce/PKCE-shape invariants where the scaffold supports them,
  - managed-prefix group mapping,
  - JIT user creation behavior as a plan or runtime result,
  - local override boundaries.

Expected result:

- COMPLETE 2026-06-30: Redmine lane advanced from
  `source_scaffold_extracted_offline_checked` to `local_runtime_tested` in the
  local Redmine 6 + Keycloak lab. The proof includes OIDC redirect/callback,
  Redmine session establishment, durable subject persistence, and
  AARC-G069-to-Redmine group sync.

Non-claims:

- No production Redmine plugin release.
- No managed production group synchronization.
- No issue or project content access.

## Phase 4 — LimeSurvey Admin Identity Lab

Purpose: test administrative identity mapping while preserving the survey-data
boundary.

Planned work:

- Stand up LimeSurvey locally.
- Evaluate feasible OIDC/SAML integration path for administrator login or import
  records.
- Test:
  - admin identity claim mapping,
  - local group derivation,
  - soft deprovisioning plan output,
  - survey-response boundary enforcement.

Expected result:

- LimeSurvey lane gains either stronger offline/runtime evidence or a documented
  blocker if the upstream plugin path is not suitable for a neutral lab.

Non-claims:

- No participant-flow testing.
- No survey-response handling.
- No RemoteControl API mutation unless a future synthetic-only harness is
  explicitly scoped.

## Phase 5 — Proxy-Header Lab for Posit Workbench and Shiny

Purpose: validate the proxy-header helper model without requiring production
Posit infrastructure.

Planned work:

- Add a small local reverse proxy harness.
- Generate signed or fixed synthetic identity headers from Keycloak claims.
- Test header generation and fail-closed behavior.
- Keep the target application simulated unless a legitimate local Posit/Shiny
  test image is available.

Expected result:

- Posit/Shiny helpers gain runtime evidence for header construction and boundary
  behavior, even if the target apps remain simulated.

Non-claims:

- No production Posit Workbench or Shiny Server deployment claim.
- No server license or commercial-feature claim.

## Phase 6 — Federation Proxy and Academic-Stack Realism

Purpose: add realism after the simple OIDC/SAML labs are stable.

Candidate tools:

- SATOSA for OIDC/SAML proxying and attribute mediation.
- Shibboleth IdP for heavier academic SAML behavior.
- COmanage, Indigo IAM, or eduTEAMS-style patterns as future research
  collaboration references, only if the repo needs that depth.

### Phase 6a — SATOSA SAML→OIDC Proxy (closed, 2026-07-01)

Reused the RFIC-LAB-02 SimpleSAMLphp IdP unchanged as the upstream SAML source;
added a pinned-digest SATOSA proxy (SAML2 backend + OpenID Connect frontend) and
a synthetic in-script OIDC client. `local_runtime_tested`, reproduced twice from
a clean rebuild — all six synthetic personas released and parsed correctly
through the proxy, `dave-missing-id` still fails closed.

What was learned (the actual purpose of the phase):

- pysaml2's own bundled attribute-converter maps silently translate 4 of 5
  released SAML attributes to friendly names before the proxy's own attribute
  mapping ever runs — a fact invisible from reading the wire-format assertion
  alone.
- The fifth attribute (voPersonID, a REFEDS/AARC OID published after those
  bundled maps) needed a purpose-built attribute-converter map, not a generic
  "allow unknown attributes" setting — a raw OID survives that setting but then
  fails a *second*, independent lookup that treats `.` as a nested-path
  separator.
- The proxy's own handling of a missing durable-subject attribute is an
  unguarded internal lookup that crashes with a proxy-level HTTP 500, not a
  clean OIDC-level denial — a stronger and uglier failure mode than a simple
  protocol-level "no consent" response.

Non-claims: no federation membership, no production trust-framework
certification, no replacement for a deployer's own metadata, privacy, and
incident-response obligations.

### Phase 6b — Shibboleth IdP Upstream (planned)

Purpose: exercise heavier academic-SAML realism (attribute-resolver,
attribute-filter, persistent NameID) by replacing or adding a real Shibboleth
IdP upstream of the same SATOSA proxy. Expected to need only metadata and
attribute-name adjustments on the SATOSA side, not a redesign — confirming that
reuse would itself be a finding. JVM-heavy and config-dense; scoped as its own
multi-iteration build, not a quick follow-on to 6a.

Planned work:

- Document a proxy-lab topology with Shibboleth as the upstream IdP.
- Test whether claims survive protocol translation through the same proxy.
- Record where ownership, assurance, and incident-response evidence would need
  to live in a real deployment.

Expected result:

- Stronger explanation of delegated IdP and proxy visibility limits.

Non-claims:

- No federation membership.
- No production trust-framework certification.
- No replacement for a deployer's own metadata, privacy, and incident-response
  obligations.

## Phase 7 — LIMS Runtime Discipline

Purpose: avoid turning LIMS helpers into unsafe data-plane integrations.

Planned work:

- Keep SENAITE, Baobab, OpenELIS, and iSkyLIMS in source-mapped/helper mode until
  a clean synthetic lab can be built.
- If a local LIMS lab is added, restrict it to:
  - login or role vocabulary,
  - synthetic users,
  - synthetic groups,
  - synthetic authorization plans.
- Do not read or generate lab, clinical, patient, specimen, result, or report
  data unless a separate synthetic-data harness is explicitly designed.

Expected result:

- LIMS lanes deepen only where the IAM boundary remains clear.

Decision matrix: [`docs/LIMS_RUNTIME_DISCIPLINE_MATRIX.md`](docs/LIMS_RUNTIME_DISCIPLINE_MATRIX.md)
(2026-07-02). Outcome — keep all four LIMS lanes source-mapped;
`RFIC_LIMS_RUNTIME_BUILD_APPROVED=false` stands. Baobab = DO_NOT_BUILD (a lab adds
no capability over its existing synthetic tests); SENAITE / OpenELIS / iSkyLIMS =
NEEDS_OPERATOR_DECISION. If a single LIMS identity-plane runtime lab is ever
elected, smallest-safest-first = iSkyLIMS > OpenELIS > SENAITE > Baobab, scoped to
login / role-vocabulary / synthetic-users / synthetic-groups /
synthetic-authorization-plans only. Category-shift note: a LIMS runtime lab proves
app-internal RBAC, **not** the federation identity-claim contract that
LAB-01 … LAB-06b prove — it must not be reported as extending the federation proof
and gets no numbered Public-Release-Milestone entry alongside the federation-proxy
labs.

## Public Release Milestones

| Milestone | Candidate trigger |
|---|---|
| `v0.1.x` | Documentation, DOI, CI, or hygiene updates. |
| `v0.2.0` | Keycloak + JupyterHub local-runtime lab validated. |
| `v0.3.0` | SAML attribute-release lab validated. |
| `v0.4.0` | Redmine or LimeSurvey runtime harness validated. |
| `v1.0.0` | Multiple connectors validated in local runtime with stable docs, CI, and no known boundary ambiguity. |

## Immediate Next Execution Chain

`RFIC-LAB-02-SIMPLESAMLPHP-ATTRIBUTE-RELEASE`

Deliverables:

- `labs/simplesamlphp-attribute-release/README.md`
- `labs/simplesamlphp-attribute-release/docker-compose.yml`
- SimpleSAMLphp IdP and SP configuration with distinct hostnames.
- Synthetic SAML attributes for durable subject, profile, affiliation,
  entitlements, and optional assurance.
- Attribute-array-to-RFIC-claim bridge helper.
- Runtime smoke script.
- Tests that assert SAML attribute release and RFIC claim/entitlement mapping.
- A lab receipt that records exact proof state and non-claims.

Hard boundaries:

- No real federation contact.
- No real user identifiers.
- No production target service or federation metadata registration.
- No secrets committed.
- No claim beyond local runtime validation.

Source seed:

- `docs/RFIC_LAB_02_SIMPLESAMLPHP_ATTRIBUTE_RELEASE_SOURCE_CANON.md`
- `handoffs/RFIC_LAB_02_SIMPLESAMLPHP_ATTRIBUTE_RELEASE_CHAIN_SEED_2026-06-30.md`

## Reference Grounding

The roadmap is grounded in current public identity and research-federation
patterns:

- Keycloak for local OIDC/SAML IdP behavior.
- SimpleSAMLphp for SAML attribute-release testing.
- SATOSA and Shibboleth for later federation/proxy realism.
- AARC-G069 for group and role entitlement syntax.
- REFEDS R&S, Sirtfi, and REFEDS Code of Conduct 2.0 as alignment references,
  not certifications.
- Helmholtz AAI attribute release and the source-mapped LimeSurvey
  `AuthHelmholtzAAI` plugin's claim map, captured in
  `docs/HELMHOLTZ_AAI_ATTRIBUTE_BASELINE.md`.
