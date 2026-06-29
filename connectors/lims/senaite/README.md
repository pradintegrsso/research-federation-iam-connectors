# SENAITE LIMS Lane

Status: `source_mapped_helper_offline_tested`

This lane maps SENAITE identity-governance surfaces before attempting any
runtime connector.

SENAITE is the first LIMS target for this repository because its public source
exposes the relevant research IAM questions:

- Plone/Bika users and groups
- lab roles such as Analyst, Verifier, Publisher, Sampler, Preserver,
  LabManager, and LabClerk
- dynamic local roles
- client/contact access boundaries
- JSON API permission gates
- workflow and transition permissions

The implemented helper is intentionally narrow:

- maps federation entitlements to candidate SENAITE lab roles
- records client-scope intent when explicitly supplied by a rule
- refuses lab data, sample data, biospecimen data, patient data, and result
  processing
- does not call SENAITE, Plone, JSON API, OIDC, SAML, LDAP, or any live system

See:

- `docs/SENAITE_SOURCE_SPEC_MATRIX.md`
- `docs/matrices/senaite_source_spec_matrix.json`
