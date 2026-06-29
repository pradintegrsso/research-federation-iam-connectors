# iSkyLIMS LIMS Lane

Status: `source_mapped_helper_offline_tested`

This lane maps iSkyLIMS identity-governance surfaces before attempting any
runtime connector.

iSkyLIMS (BU-ISCIII) is a Django LIMS whose public source exposes the relevant
research IAM questions:

- Django users and groups
- group-name-based roles: `WetlabManager` (wetlab/sequencing) and
  `ServiceManager` (bioinformatics service management)
- the `has_group` template filter and `check_user_group` view utility
- per-user sharing groups created on user edit
- center/position profile context
- the Django admin user/profile IAM surface
- `@login_required` view gating, a hardcoded `username == 'admin'` gate, and a
  REST API layer that lacks the view-layer group gate
- email-domain-restricted self-registration

The implemented helper is intentionally narrow:

- maps federation entitlements to candidate iSkyLIMS groups/roles
- records center-scope intent when explicitly supplied by a rule
- refuses sample, library-prep, sequencing-run, project, resolution, result,
  and patient/clinical data fields
- does not call iskylims, Django, the REST API, OIDC, SAML, LDAP, or any live
  system

This lane is not affiliated with or endorsed by BU-ISCIII or the iSkyLIMS
project.

See:

- `docs/ISKYLIMS_SOURCE_SPEC_MATRIX.md`
- `docs/matrices/iskylims_source_spec_matrix.json`
