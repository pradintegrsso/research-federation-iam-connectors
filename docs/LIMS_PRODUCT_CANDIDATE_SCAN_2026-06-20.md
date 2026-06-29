# LIMS Product Candidate Scan -- 2026-06-20

Status: `SOURCE_CANDIDATE_SCAN`

Purpose: identify a concrete open-source LIMS family before materializing a
research-federation IAM helper. This prevents the LIMS lane from becoming a
generic abstraction detached from real lab authorization models.

## Scan Rule

Do not build a generic LIMS connector until a target product family is chosen
and its identity surfaces are source-mapped.

For each candidate, prefer:

1. active public source repository
2. visible user/role/permission model
3. API or extensibility surface
4. relevance to research institutions
5. manageable public-boundary posture for a future shareable repo

## Candidates

| Candidate | Public Source | Captured HEAD | Identity / Governance Signals | Fit |
|---|---|---:|---|---|
| SENAITE | `https://github.com/senaite/senaite.core` | `039c7e7cfa01d08817bdd48684ebc9c01989b334` | Plone/Bika role model, explicit permissions packages, local-role adapters, JSON API, linked client-user change history, lab roles such as Analyst, Verifier, Publisher, Sampler, Preserver, LabManager. | Highest. Best first target for a source-backed research LIMS identity lane. |
| Baobab LIMS | `https://github.com/BaobabLims/baobab.lims` | `78e27463bf20b22af14ea52de70d39c2f69551cb` | Biobank-focused Plone/Bika-derived LIMS, client contacts, user roles, JSON API routes, lab roles in test setup. | High but narrower. Useful second target for biobank/sample-lifecycle specialization. |
| iSkyLIMS | `https://github.com/BU-ISCIII/iskylims` | `51dd187273a9180adae64a10b5c251795141c7d0` | Django auth, groups, user profiles, wet-lab/dry-lab workflow APIs. | Medium. Strong genomics-lab fit, but narrower than SENAITE. |
| OpenELIS Global 2 | `https://github.com/DIGI-UW/OpenELIS-Global-2` | `8af0bf8fcbda18baff0ed651ce80216fa64834a5` | Spring Security, SAML logout flow, many role-gated frontend routes, PreAuthorize checks, system-user audit model, role/user-role services. | Medium-high technically, but public-health/clinical LIS rather than general research LIMS. Higher regulatory/data-boundary risk. |
| Bika / Ingwe family | `https://github.com/bikalims/bika.lims` | not cloned in this pass | Built on SENAITE foundation; analytical workflows, sample tracking, role/audit language. | Secondary. Relevant family context; inspect after SENAITE if needed. |

## Decision

Choose **SENAITE** as the first LIMS source-backed target.

Reasoning:

- It is an active open-source LIMS family with a public GitHub organization and
  visible source.
- It is general enough for research institutions, unlike OpenELIS
  public-health/clinical emphasis or iSkyLIMS genomics specialization.
- Its source exposes the exact IAM surfaces this repo cares about: users,
  groups, lab roles, client/contact access, local roles, JSON API, and workflow
  permissions.
- Its Plone/Bika/SENAITE lineage also gives a path to compare Baobab later
  without starting from a totally different product family.

## Concrete Source Signals From SENAITE

Observed during local source scan:

- `src/senaite/core/config/roles.py`
- `src/senaite/core/permissions/localroles.py`
- `src/senaite/core/adapters/localroles.py`
- `src/bika/lims/permissions.py`
- `src/bika/lims/permissions.zcml`
- `src/bika/lims/jsonapi/`
- `src/senaite/core/tests/test_jsonapi_security.py`
- `CHANGES.rst` entries for linked users, client access, client role handling,
  dynamic local-role provider behavior, JSON API user operations, login
  details, and lab workflow permissions.

These are sufficient to justify a source-mapping pass. They are not sufficient
to claim a working SENAITE connector.

## Next Chain

`LIMS-SENAITE-SOURCE-SCAN-v1`

Scope:

1. Create `connectors/lims/senaite/` as a source-mapping lane, not runtime code.
2. Map SENAITE identity surfaces:
   - authentication substrate
   - users and groups
   - global roles
   - local roles / dynamic local roles
   - client/contact linkage
   - JSON API exposure
   - workflow permission boundaries
3. Emit a feature/spec matrix comparable to the LimeSurvey matrix.
4. Decide whether a small pure Python helper is justified after the matrix,
   probably for federation-entitlement-to-lab-role/access-plan translation.

Do not clone vendor source into this repository unless license and public
boundary are reviewed. Use source references and minimal excerpts only.

## Non-Claims

- No HIFIS-specific LIMS implementation was found.
- No SENAITE runtime connector exists in this repo yet.
- No live SENAITE instance was contacted.
- No clinical, sample, patient, biospecimen, or lab-result data is in scope.
- This scan does not authorize public GitHub publication.
