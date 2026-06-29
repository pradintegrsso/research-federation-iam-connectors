# Baobab LIMS Lane

Status: `source_mapped_helper_offline_tested`

This lane maps Baobab LIMS identity-governance surfaces before attempting any
runtime connector. Baobab is a Plone/Bika-derived biobank LIMS, and it is not
affiliated with or endorsed by the BaobabLims project.

Baobab is a research-IAM target because its public source exposes the relevant
authorization questions:

- custom BAOBAB-namespaced Plone permissions
- nine declared roles (Analyst, Client, LabClerk, LabManager, EMS, Manager,
  Sampler, SampleCoordinator, and biospecimen-workflow roles)
- per-workflow-state permission matrices with `acquire`/`acquired=False` scope
- runtime content filtering (EMS ISharableSample, Client path isolation)
- Bika JSON API permission gates and CSRF authenticator guards

The implemented helper is intentionally narrow:

- maps federation entitlements to candidate Baobab lab roles
- records client-scope intent when explicitly supplied by a rule
- refuses biospecimen, sample, subject, storage, kit, inventory, shipment, and
  audit data
- does not call baobab, Plone, the Bika JSON API, OIDC, SAML, LDAP, or any live
  system

See:

- `BAOBAB_SOURCE_SPEC_MATRIX.md`
- `docs/matrices/baobab_source_spec_matrix.json`
