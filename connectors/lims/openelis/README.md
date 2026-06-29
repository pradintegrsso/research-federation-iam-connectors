# OpenELIS-Global LIMS Lane

Status: `source_mapped_helper_offline_tested`

This lane maps OpenELIS-Global identity-governance surfaces before attempting
any runtime connector.

OpenELIS-Global-2 is a LIMS target for this repository because its public source
exposes the relevant research IAM questions:

- Spring-Security filter chains (form login, SAML2/Keycloak, OIDC, X.509, Basic)
- ROLE_* authority normalization (Global Administrator aliases to ROLE_ADMIN)
- per-role system_role_module CRUD-flag permissions
- account-state checks (disabled, locked, credentialsExpired)
- BCrypt password hashing and default admin bootstrap
- the REST / analyzer bridge Basic-auth surface

The implemented helper is intentionally narrow:

- maps federation entitlements to candidate OpenELIS roles
- records lab-unit-scope intent when explicitly supplied by a rule
- skips privileged roles unless explicitly allowed
- refuses sample, specimen, analysis, patient, result, and report data
- does not call OpenELIS, Keycloak, the REST/analyzer bridge, OIDC, SAML, X.509,
  or any live system

This lane is not affiliated with, endorsed by, or connected to the OpenELIS
Global project or DIGI-UW.

See:

- `docs/OPENELIS_SOURCE_SPEC_MATRIX.md`
- `docs/matrices/openelis_source_spec_matrix.json`
