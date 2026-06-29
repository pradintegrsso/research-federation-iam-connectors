# ILIAS Connector Lane

Status: `profile_access_plan_helper_offline_tested`

This lane covers learning-platform identity integration where federation claims
are mapped into ILIAS user-profile fields and reviewed local role/membership
plans.

Implemented helper:

- `research_federation_iam.ilias.build_user_profile`
- `research_federation_iam.ilias.build_access_plan`

Official-doc alignment:

- ILIAS OIDC support exposes a limited profile-field surface, so this helper
  keeps profile mapping separate from role assignment.
- ILIAS LDAP/authentication setups can carry richer local role mapping, but the
  local ILIAS configuration remains authoritative.
- Course/group membership is not inferred merely because a user authenticated.

Proof boundary:

- Offline unit-tested helper only.
- No ILIAS runtime validation.
- No API automation, role grant, or course membership mutation.
