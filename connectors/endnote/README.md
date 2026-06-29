# Endnote Connector Lane

Status: `eligibility_helper_offline_tested`

This lane covers research-tool or license-gated access mapping where eligibility
may depend on affiliation, group, or center-level entitlement.

Implemented helper:

- `research_federation_iam.endnote.evaluate_eligibility`
- `research_federation_iam.endnote.center_entitlement_groups`

Connector concerns:

- Eligibility from affiliation evidence such as `employee@login.helmholtz.de`.
- Eligibility from center/project entitlement groups.
- Optional rule behavior: match any condition, or require all configured
  conditions.
- Separation between eligibility evidence and actual software/license
  provisioning.

Proof boundary:

- Offline unit-tested helper only.
- No EndNote deployment validation.
- No account creation, software download, or license-server provisioning.
