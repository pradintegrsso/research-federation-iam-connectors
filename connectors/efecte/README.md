# Efecte Connector Lane

Status: `person_access_plan_helper_offline_tested`

This lane covers service-management identity integration where federation
claims are mapped into person/user-card inputs and reviewed local requester,
agent, or integration-user access plans.

Implemented helper:

- `research_federation_iam.efecte.build_person_record`
- `research_federation_iam.efecte.build_access_plan`
- `research_federation_iam.efecte.assert_no_ticket_content_fields`

Public-doc alignment:

- Public Efecte integration references describe REST/API access as requiring a
  local technical user, roles, folder/template permissions, and External API
  permissions.
- This helper therefore treats API/integration users separately from human
  federation identities.
- Ticket/request content is mechanically out of scope.

Proof boundary:

- Offline unit-tested helper only.
- No Efecte runtime validation.
- No ticket, request, attachment, folder, template, or queue mutation.
