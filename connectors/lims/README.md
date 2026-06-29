# LIMS Connector Lane

Status: `source_mapped_helper_offline_tested`

This lane is reserved for lab information management systems. LIMS integrations
need stronger local authorization review than login-only integrations because
federated identity rarely answers all lab-role, sample, instrument, and audit
requirements by itself.

## Current Decision

Do not build a generic LIMS connector.

A public source scan found multiple real open-source LIMS families. The first
source-backed target is SENAITE because it exposes visible users, groups, lab
roles, dynamic local roles, client/contact access, JSON API, and workflow
permission surfaces.

Built lane:

`LIMS-SENAITE-SOURCE-SCAN-v1`

That lane maps source-backed identity behavior and adds a conservative
entitlement-to-lab-role helper. No runtime SENAITE connector exists yet.

See:

- `connectors/lims/senaite/README.md`
- `docs/SENAITE_SOURCE_SPEC_MATRIX.md`
- `docs/matrices/senaite_source_spec_matrix.json`
- `docs/LIMS_PRODUCT_CANDIDATE_SCAN_2026-06-20.md`
- `docs/CONNECTOR_SOURCE_INVENTORY_2026-06-20.md`
