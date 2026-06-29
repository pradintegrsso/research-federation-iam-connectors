# Architecture

STATE: CURRENT
AUTHORITY: REPO_LOCAL
DERIVED_FROM: src/research_federation_iam/, connectors/, tests/, docs/matrices/
LAST_VERIFIED: 2026-06-21

---

## Component Map

```
research_federation_iam_connectors/
|
+-- src/research_federation_iam/          <- installable package (Apache-2.0)
|   |-- __init__.py                       <- single public export surface
|   |-- claims.py                         <- common claim + entitlement layer
|   |-- jupyterhub.py                     <- JupyterHub / OAuthenticator lane
|   |-- posit_proxy.py                    <- Posit Workbench + R Shiny proxy lane
|   |-- limesurvey.py                     <- LimeSurvey admin identity lane
|   |-- ilias.py                          <- ILIAS profile/access-plan lane
|   |-- efecte.py                         <- Efecte person/access-plan lane
|   |-- endnote.py                        <- EndNote eligibility lane
|   |-- senaite.py                        <- SENAITE LIMS role-plan lane
|   |-- baobab.py                         <- Baobab LIMS role-plan lane
|   |-- openelis.py                       <- OpenELIS role-plan lane
|   `-- iskylims.py                       <- iSkyLIMS Django group lane
|
+-- connectors/                           <- per-service artifacts
|   |-- jupyterhub/                       <- backwards-compat shim + README
|   |-- redmine/
|   |   |-- generic_scaffold/             <- neutral Apache-2.0 original scaffold
|   |   `-- source_scaffold/              <- upstream-licensed Helmholtz scaffold
|   |-- limesurvey/upstream_source/       <- AuthHelmholtzAAI PHP source (MIT)
|   |-- posit/, rshiny/, ilias/,          <- README only; impl in src/
|       efecte/, endnote/
|   `-- lims/senaite/, baobab/,           <- README only; impl in src/
|       openelis/, iskylims/
|
+-- docs/
|   |-- matrices/                         <- source-spec matrices + AARC-G069 conformance
|   `-- *.md                              <- alignment, taxonomy, identity contract docs
|
`-- tests/                                <- 179 pytest unit tests (offline/synthetic)
```

---

## Data Flow

```
Caller (upstream) provides user-info claims dict
  |
  v
claims.py: normalize_claims()
  -> selects subject_key (voperson_id > sub)
  -> parses entitlements (AARC-G069 URN matching)
  -> builds FederationClaims dataclass
  |
  v
Connector-specific helper module
  -> maps FederationClaims -> target-service plan/record/decision
  -> enforces data-plane boundary (raises Out-of-Scope exception for blocked fields)
  -> returns dataclass (plan object)
  |
  v
Caller receives plan object
  -> uses for provisioning guidance, import record generation, eligibility check
  -> no live call is made by this library
```

No data flows to any external endpoint. All transformation is in-process and
pure-functional. Source: `src/research_federation_iam/claims.py`,
`src/research_federation_iam/*.py`.

---

## Key Boundaries

### De-identification / data-plane wall

Each connector module contains a hard exception type that fires if a caller
attempts to pass data-plane fields through the IAM helper:

| Module | Exception type | Blocked surface |
|---|---|---|
| `limesurvey.py` | `SurveyResponseDataOutOfScope` | survey response content |
| `senaite.py` | `SenaiteLabDataOutOfScope` | lab sample/result/biospecimen/patient data |
| `baobab.py` | `BaobabDataOutOfScope` | biospecimen/sample/result data |
| `openelis.py` | `OpenElisDataOutOfScope` | clinical/patient/specimen/result data |
| `iskylims.py` | `IskyLimsDataOutOfScope` | wet-lab/dry-lab/clinic/patient data |
| `efecte.py` | `EfecteTicketContentOutOfScope` | ticket/request content |
| `endnote.py` | `EndNoteProvisioningOutOfScope` | software/license provisioning |
| `ilias.py` | `IliasUnsupportedAutomation` | course membership automation |

Source: each named module file.

### No-silent-zero

The claim parser raises `MissingRequiredClaim` (a `ValueError` subclass) if no
durable subject key can be established. Connectors do not silently fall back to
empty or anonymous identity. Source: `src/research_federation_iam/claims.py`.

### Planning-only proposals

`OpenElisPermissionModulePlan` and `propose_permission_module` (OE-F11) and
`OPENELIS_ACTION_CONSTANTS`/`resolve_action_constants` (OE-F14) are explicitly
modeled as vocabulary and planning proposals only. They do not represent
effective access; the real permitted-pages set is a runtime DB read in
OpenELIS. Source: `src/research_federation_iam/openelis.py` docstring.

### Offline / synthetic proof rung

All helpers are tested against synthetic claim dicts only. No live OIDC IdP,
no live target application, no live federation endpoint is contacted anywhere
in the test suite. Source: `tests/` directory (179 tests, all offline).

---

## Entitlement Namespace Defaults

Default namespace: `helmholtz.de` (Helmholtz AAI AARC-G069 URN prefix
`urn:geant:helmholtz.de:group:...`). Configurable via `entitlement_namespace`
parameter on `normalize_claims` and `parse_entitlement`. Source:
`src/research_federation_iam/claims.py` constants `AARC_G069_PREFIX`,
`DEFAULT_ENTITLEMENT_NAMESPACE`.

---


## License Topology

| Surface | License |
|---|---|
| `src/research_federation_iam/` (original work) | Apache-2.0 |
| `connectors/redmine/generic_scaffold/` (original work) | Apache-2.0 |
| `connectors/redmine/source_scaffold/redmine_helmholtz_oidc/` (upstream) | upstream license (see NOTICE) |
| `connectors/limesurvey/upstream_source/AuthHelmholtzAAI/` (upstream PHP) | MIT |
| LIMS source-spec matrices (`docs/matrices/*.json`) | describe public upstream; no upstream source vendored |

Source: `LICENSE`, `NOTICE`, `pyproject.toml`, `CITATION.cff`.
