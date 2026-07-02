# LIMS Runtime Discipline — Decision Matrix

Status: `RUNTIME_DISCIPLINE_DECISION_MATRIX` — a scoping/decision matrix over four
already-source-mapped LIMS lanes. No runtime lab was built or scaffolded in the
authoring of this document; `RFIC_LIMS_RUNTIME_BUILD_APPROVED = false` (default).

This repository is an **unofficial, offline helper layer** (see
[`../DISCLAIMER.md`](../DISCLAIMER.md)).

## What this answers

One question per LIMS target: **is there a clean, synthetic, identity-only
local-runtime path** — login / role vocabulary / synthetic users / synthetic
groups / synthetic authorization plans — that could be built **without ever
reading or generating** lab, clinical, patient, specimen, sample, result, report,
sequencing, project-resolution, client, shipment, or biospecimen data?

The four LIMS lanes (`senaite.py`, `baobab.py`, `openelis.py`, `iskylims.py`) are
today **source-mapped role-vocabulary + role-PLAN helpers** — pure-Python,
offline, dependency-free (they consume only the shared `claims.py` AARC-G069
parser), each firewalled by a `*DataOutOfScope` exception plus an
`assert_no_*_data_fields` deny-list. **That layer is done and correctly bounded;
nothing in it needs building or fixing** (60/60 tests green across the four lanes).
The only open question is whether to **escalate** any lane from source-mapped
helper to a live synthetic runtime lab.

### Category-shift caveat (load-bearing — read before the matrix)

Every prior RFIC runtime lab (LAB-01 … LAB-06b) validated the **federation
identity-claim contract**: do OIDC/SAML claims (durable subject, groups,
entitlements) survive an IdP/proxy hop and land correctly at a target login
boundary? A LIMS runtime lab would instead exercise **one application's internal
RBAC / group-gate model** given an already-established local session. None of the
four LIMS modules exercise an OIDC/SAML ingress; they reuse `normalize_claims()`
as synthetic input. **A LIMS runtime lab therefore proves something structurally
different from — and weaker for the RFIC federation thesis than — the existing
labs, and must never be reported alongside LAB-01 … LAB-06b as if it extended the
federation-claim proof.** This makes the current source-mapped posture the correct
default on the merits, not merely by caution.

---

## SENAITE (Plone/Bika family; Python/Zope; pinned `senaite.core@039c7e7c`, GPL-2.0)

**Identity-plane surface.** `SENAITE_LAB_ROLES` (Analyst, LabClerk, LabManager,
Preserver, Publisher, Sampler, Verifier), `SENAITE_PRIVILEGED_ROLES` (Manager,
Owner, Site Administrator; skipped unless `allow_privileged=True`),
`SENAITE_HIDDEN_OR_BASE_ROLES` (9 Plone base roles, referenced in review notes
only), `SenaiteRoleRule` / `SenaiteAccessPlan`, and `build_senaite_access_plan()`
— a pure function over `normalize_claims()` output producing a **planning
artifact, explicitly not effective access**. `client_uid` is carried as opaque
string metadata only. Guards: `assert_no_lab_data_fields()` deny-list +
`lab_data_in_scope` hard-raise (`SenaiteLabDataOutOfScope`) + `SenaiteUnsupportedRole`.

**Forbidden data-plane surfaces.** Plone auth substrate; dynamic local roles
(`IDynamicLocalRoles` / `getRolesInContext`); the JSON-API permission gate;
user-enumeration and catalog-read API routes; workflow/transition permissions
(verify / publish / edit results); `ClientShareableLocalRoles` linkage; and the
lab-data field family (deny-list only). No Plone/Bika/JSON-API/OIDC/SAML/LDAP
contact exists anywhere in the module.

**Synthetic lab feasibility — PARTIALLY_SEPARABLE, proximity MEDIUM.**
Global-role-only assignment (Analyst/LabManager against fabricated Plone accounts,
zero client and zero sample content) is cleanly synthetic-feasible. But SENAITE's
**own source** shows effective access is not determined by global role name
alone — it needs dynamic local-role adapters and client/contact linkage. The one
client-scoped fixture already in the test suite cannot be demonstrated end-to-end
without instantiating at least a bare `Client` content object, and `Client` is a
billing/reporting entity in SENAITE's model — one hop into the data plane even
when empty of samples.

**Required assets (if ever built).** A local Plone + `senaite.core` install
(non-trivial buildout/Docker, not in this repo); synthetic PII-free accounts;
zero client/sample content for the global-role-only slice; a harness calling
Plone membership/rolemap APIs.

**Stop conditions.** Any `Client` object carrying a realistic sample/analysis/
result/instrument field; any JSON-API call (even against synthetic data); any
Plone user/group/role mutation; any workflow transition; any attempt to prove
*effective access* rather than a *role proposal*; any live IdP contact.

**Recommendation: NEEDS_OPERATOR_DECISION.** The helper is safe as-is. The open
choice is narrow — a global-roles-only lab (no `Client`, no samples) likely stays
inside the non-negotiables, but that is a *more conservative* thing than
validating the full access plan including client-scoped roles, which drifts toward
exactly the surfaces SENAITE's own matrix flags. With build-approved false, that
scope choice is an operator decision, not a default either way.

---

## Baobab (Plone/Bika-family fork; pinned `BaobabLims/baobab.lims@78e2746`, GPL-3.0)

**Identity-plane surface.** `build_baobab_access_plan()` maps a federation
entitlement to `BAOBAB_ROLES` labels; `BAOBAB_PRIVILEGED_ROLES` (LabManager,
Manager) behind `allow_privileged=True`; `BAOBAB_HIDDEN_OR_BASE_ROLES` documented
as not-matched; `client_uid` pass-through metadata only; frozen
`BaobabRoleRule` / `Match` / `AccessPlan` (labels + provenance, no object-model or
workflow state); mandatory `review_notes` disclaiming per-workflow-state maps,
the EMS sharable-sample filter, Client path-scope, and the Manage-Shipments
mutation surface. Guards: `assert_no_baobab_data_fields()` + `BaobabDataOutOfScope`
+ `lab_data_in_scope` hard-reject.

**Forbidden data-plane surfaces.** Biospecimen sample-workflow role-permission
matrix; project workflow maps; kit/inventory/shipment management (Client mutation);
the EMS runtime content filter; role-based dashboard redirect; JSON-API and CSRF
guards; audit-log checks; biospecimen field permissions; Client-scoped
project-listing path restriction. An 18-term forbidden field vocabulary is
mechanically enforced.

**Synthetic lab feasibility — PARTIALLY_SEPARABLE, proximity MEDIUM, but a lab
adds no capability.** The synthetic entitlement→AccessPlan path is **already fully
demonstrated offline** by `test_baobab.py` (6 unit + 5 matrix-fidelity tests, all
synthetic). A standalone lab would repackage existing pure-function tests as a
demo runtime, not extend coverage. The runtime-only surfaces are Python view-layer
behavior not reconstructable from rolemap/workflow XML — a lab that touched them
would leave the identity plane.

**Required assets.** None — capability is already covered by existing synthetic
fixtures. A demo/CLI wrapper would need only synthetic entitlement strings + rule
definitions; no Plone/Bika instance, no IdP, no network target.

**Stop conditions.** Any evaluation of workflow-state or `acquire` logic; any
reproduction of the EMS/Client runtime filtering; any `client_uid` verification
against a real container; any treatment of a Client-role match as
shipment-dispatch authorization; any live Baobab/Plone/JSON-API contact or role
mutation; any input hitting the forbidden field vocabulary.

**Recommendation: DO_NOT_BUILD.** The identity-plane surface is already built,
tested, and matrix-documented at the right depth for an offline planning helper,
and avoids every runtime surface by construction. A synthetic lab adds nothing the
tests do not already prove. The residual concern — Client/EMS matches sitting one
interpretive hop from named mutation/visibility guards — is a docstring/type
hardening question on the *existing* module (e.g. a warning field on the access
plan when a Client/EMS role matches), not a case for new runtime construction.

---

## OpenELIS Global 2 (Java 11+/Spring Boot/Spring Security, DB-backed; pinned `DIGI-UW/OpenELIS-Global-2@8af0bf8`, MPL-2.0)

**Identity-plane surface.** `OPENELIS_ROLES` (7 functional Spring roles),
`OPENELIS_PRIVILEGED_ROLES` (Global/User-Account Administrator; skipped unless
`allow_privileged`), `OPENELIS_ACTION_CONSTANTS` + `OPENELIS_ACTION_TO_FLAG`
crosswalk, `OPENELIS_PERMISSION_FLAGS` + `propose_permission_module()` — a
**planning proposal only**, with three separate docstring/review-note statements
that it is *not* effective permitted-pages. `OpenElisRoleRule`/`Match`/`AccessPlan`;
password policy, login-failure handling, and default-admin bootstrap documented as
boundaries with no credential content. Guard: `assert_no_lab_data_fields()` +
`OpenElisDataOutOfScope`. Heaviest module (~398 lines, multiple auth chains, a
separate CRUD-flag table).

**Forbidden data-plane surfaces.** analysis/patient/report/result/sample/specimen
fields; the `system_role_module` runtime DB read (named out-of-scope three times);
any live OIDC/SAML/X.509/Basic flow or IdP contact; default-admin credential
content; BCrypt hash values; live account-state reads; runtime execution of any
result-update action.

**Synthetic lab feasibility — PARTIALLY_SEPARABLE, proximity HIGH (highest of the
four).** Technically feasible but highest-cost and highest-proximity-risk. A
synthetic lab needs a Spring Boot + Spring Security app, a relational subset
(`LoginUser` + `system_role_module` tables only, no clinical schema) to make the
CRUD-flag plan observable as a genuine runtime artifact, and **deliberately
non-clinical** module-name fixtures — OpenELIS's own source vocabulary is
result-shaped and sits right at the clinical boundary. A live Spring app makes
"keep synthetic module names from reading as clinical-adjacent" a harder invariant
to hold than a pure-dataclass helper with a hard-coded forbidden-field set.

**Required assets.** Spring Boot + Spring Security (heavier than Plone/Django); a
DB subset of `LoginUser` + `system_role_module` only, no clinical schema; synthetic
non-clinical module-name fixtures; an isolated container/VM with no egress and no
vendored upstream source; an explicit restatement in any lab README that the
CRUD-flag proposal is not `system_role_module` runtime truth.

**Stop conditions.** Any fixture/output including a clinical-shaped module name as
more than an inert opaque string; any live OpenELIS/IdP/REST contact; any Spring
user/group/role mutation; any attempt to make the CRUD-flag proposal read as
effective permitted-pages; a fifth target or matrix-deepening past the current
feature set without operator direction.

**Recommendation: NEEDS_OPERATOR_DECISION** (with a leaning note). The module is
clean, bounded, and offline; nothing needs fixing. If a build were greenlit,
OpenELIS is technically the **most differentiated** of the four to prove live
("federation claim → Spring GrantedAuthority → CRUD-flag lookup" with zero clinical
schema) — but also the **most expensive and highest-proximity-risk**. If the goal
were merely "prove one LIMS identity-plane runtime lab exists," a lighter Django
(iSkyLIMS) or Plone global-roles-only (SENAITE) slice would be a cheaper first
candidate. The escalation is a scope/appetite call for the operator, not a
technical blocker this audit resolves.

---

## iSkyLIMS (monolithic Django, `django.contrib.auth` Group model, DRF; pinned `BU-ISCIII/iskylims@51dd187`, GPL-3.0)

**Identity-plane surface.** `has_group` template filter; `WetlabManager` and
`ServiceManager` group gates + constants; an install fixture seeding exactly two
Groups (empty permission lists); a `Profile` model (center/position); admin
`User`+`ProfileInline`; `@login_required`; `check_user_group` + per-user
sharing-group create/delete; a hardcoded `username=='admin'` gate; DRF
Session+Basic auth (no group gate at the API layer); an allowed-email-domain
self-registration restriction. Helper: `ISKYLIMS_ROLES` /
`ISKYLIMS_PRIVILEGED_ROLES` (ServiceManager, WetlabManager),
`build_iskylims_access_plan()` (claims → role-match plan, privileged opt-in,
center metadata), `IskyLimsDataOutOfScope` + `assert_no_lab_data_fields`.

**Forbidden data-plane surfaces.** Wet-lab run/sequencing management; dry-lab
service/pipeline/resolution; clinic app views/data; REST-API sample+run payloads;
the sample/patient/library-prep/project/run field family (deny-list only); any
live Django user/group/role/sharing-group/profile mutation; any live
iSkyLIMS/REST/OIDC/SAML/LDAP contact.

**Synthetic lab feasibility — PARTIALLY_SEPARABLE, proximity MEDIUM, with a
source-fidelity catch.** A truly isolated exercise is possible only in a degraded,
source-*disconnected* form: a bare `django.contrib.auth` project (vanilla `Group`
+ a hand-written decorator, zero iSkyLIMS code) proves nothing iSkyLIMS-specific —
it is generic Django auth. To exercise iSkyLIMS's *own* functions (`has_group`,
`check_user_group`, the manager-group constants) requires importing from the
iSkyLIMS tree.

> **INFERRED (not verified against source in this read-only pass).** The general
> Django app-registry semantics — that a project's `INSTALLED_APPS` load their
> app configs and require migrations for their models to be present before the
> server boots, regardless of whether any row is written — imply that importing
> iSkyLIMS's own gate functions pulls its wet-lab/dry-lab/clinic apps' model
> classes into memory. This is a general-Django-architecture inference; it was
> **not** independently confirmed against iSkyLIMS's actual `settings.py` in this
> scoping chain (the chain is read-only over the four existing source-spec
> matrices and is not authorized to re-scan the upstream tree). If this ever
> gates a build decision, confirm it against the upstream `settings.py` first.

Net: "minimal Django + auth/Group + one decorator, no domain object" is achievable
only if the decorator is **reimplemented** rather than sourced — which weakens the
source-fidelity claim the matrix exercise exists to support.

**Required assets (if ever built).** For source fidelity: the pinned iSkyLIMS tree
(GPL-3.0, **must not be vendored** into this Apache-2.0 repo), Django + declared
deps, and a relational DB. Synthetic superuser + one or two non-privileged accounts
to exercise the group filters. A container/VM boundary so domain app code has no
execution path to any dataset.

**Stop conditions.** Any load/seed/generation of sample/library-prep/sequencing-run/
project/resolution/result/patient/clinic data (synthetic or otherwise); any
exercise of the wet-lab API views (they return sample/run payloads by design) even
read-only; any User/Group/Profile/sharing-group mutation beyond a throwaway
non-persistent sandbox; any live deployment contact; **vendoring GPL-3.0 source
into this Apache-2.0 repo**; a fifth LIMS lane before deepening an existing one.

**Recommendation: NEEDS_OPERATOR_DECISION.** iSkyLIMS is the **cleanest** of the
four at the current planning-helper layer (single group-name model, two privileged
roles, no complex workflow-state graph), and its helper+tests+matrix already
demonstrate a proof-bounded synthetic identity-plan builder. But the runtime-lab
question resolves PARTIALLY_SEPARABLE: the same views hold the group gates and the
domain apps, and a synthetic-only lab is possible only via reimplemented decorators
(weakening source fidelity) or the real tree with domain model classes loaded but
never populated. Per the repo's explicit posture (build-approved false, no fifth
target, no production-validation claim), this is exactly the class of decision
routed to the operator.

---

## Decision summary

| Target | Stack | Separability | Data-plane proximity | Recommendation |
|---|---|---|---|---|
| SENAITE | Plone/Bika (Python/Zope) | Partial | Medium | **NEEDS_OPERATOR_DECISION** |
| Baobab | Plone/Bika fork (GPL-3.0) | Partial | Medium | **DO_NOT_BUILD** |
| OpenELIS | Java/Spring Security (DB) | Partial | **High** | **NEEDS_OPERATOR_DECISION** |
| iSkyLIMS | Django (auth Group) | Partial | Medium | **NEEDS_OPERATOR_DECISION** |

**Overall: keep all four LIMS lanes source-mapped; build nothing in this chain.**
The four helper modules are already built, tested, matrix-documented, and
mechanically firewalled at the correct depth for offline planning helpers — no
mechanical work is needed on any of them.

If — and only if — the operator elects to prove **exactly one** LIMS identity-plane
runtime lab, the smallest-and-safest-first ranking is:
**iSkyLIMS > OpenELIS > SENAITE > Baobab** (Baobab: do not build — a lab adds zero
capability over its existing synthetic tests). Any such lab must be scoped to
login / role-vocabulary / synthetic-users / synthetic-groups /
synthetic-authorization-plans only, and — per the category-shift caveat above — it
proves an app-internal RBAC question, **not** the federation identity-claim
contract, and gets **no** entry on the federation-lab public-release milestone
ladder.

**Verdict: `RFIC_LIMS_RUNTIME_DISCIPLINE_SCOPED`.** The scoping is complete and
decisive; the residual build/no-build escalation on the three
NEEDS_OPERATOR_DECISION lanes is routed to the operator by this matrix, not
resolved in this read-only chain.

---

## This is NOT a LIMS integration

This matrix, and the four LIMS helper modules it decides over (`senaite.py`,
`baobab.py`, `openelis.py`, `iskylims.py`), are **source-mapped identity /
role-vocabulary and role-PLAN helpers only**. They are not SENAITE, Baobab,
OpenELIS, or iSkyLIMS integrations.

- **Helper-level only.** Each module maps a federation entitlement to that
  product's publicly observed role vocabulary. It does not call, authenticate
  against, or otherwise contact the target LIMS.
- **Planning-only proposals.** Every role/permission match is a *proposed* access
  plan, never effective access. Effective access is a runtime read against the
  target system's own database/session state (Plone dynamic local roles, the
  OpenELIS `system_role_module` table, live Django Group resolution) and is out of
  scope here.
- **No live LIMS contact of any kind.** No login; no OIDC/SAML/LDAP/Basic/X.509
  flow; no JSON-API / REST-API call; no Plone/Django/Spring user, group, or role
  mutation is performed or simulated. A `*DataOutOfScope` guard + an
  `assert_no_*_data_fields` deny-list mechanically reject any data-plane field.
- **No data plane.** No lab, clinical, patient, specimen, sample, result, report,
  sequencing, project-resolution, client, or shipment data is read, generated, or
  accepted as input — not even synthetically, in this chain.
- **No production-validation claim.** Each lane is a source-mapped matrix against a
  specific pinned public commit, not a runtime-tested or production-ready
  connector, and not a recommendation to deploy any customization.
- **Category boundary (load-bearing).** A LIMS runtime lab — if ever built — would
  exercise an application's internal RBAC / group-gate model, **not** the
  federation identity-claim contract (do OIDC/SAML claims survive an IdP/proxy hop)
  that the RFIC LAB-01 … LAB-06b labs prove. The two answer different questions;
  conflating them overstates what a LIMS lab demonstrates.
- **Unofficial / unaffiliated.** This repository and this matrix are not affiliated
  with, endorsed by, sponsored by, or maintained by SENAITE, BaobabLims,
  DIGI-UW / OpenELIS-Global, BU-ISCIII / iSkyLIMS, or any research center operating
  that software. Product and organization names are used only to describe publicly
  observable source-code role and authorization surfaces. See
  [`../DISCLAIMER.md`](../DISCLAIMER.md).

### Non-Claims

- No SENAITE, Baobab, OpenELIS, or iSkyLIMS instance was contacted.
- No LIMS source was copied into this repository (all four are pinned by reference,
  not vendored; the GPL-3.0 upstreams must never be vendored into this Apache-2.0
  repo).
- No Plone/PAS, Spring Security, Django auth, JSON-API/REST-API, OIDC, SAML, LDAP,
  X.509, or live authentication flow was exercised.
- No sample, specimen, biospecimen, patient, result, report, sequencing-run,
  project-resolution, client, or shipment data is in scope.
- No lab was built or scaffolded in this chain; `RFIC_LIMS_RUNTIME_BUILD_APPROVED=false`.
- No claim is made that any lane is a production LIMS connector, nor that a LIMS
  runtime lab would extend the RFIC federation identity-claim proof.
