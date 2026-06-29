# LimeSurvey Connector Lane

Status: `admin_identity_helper_offline_tested`

This lane covers LimeSurvey identity integration patterns in research
environments where survey access, survey administration, or participant-facing
flows may need to consume federated identity signals.

Upstream source scaffold:

- `upstream_source/AuthHelmholtzAAI/`
- Public source:
  `https://codebase.helmholtz.cloud/hifis/cloud/si/services/limesurvey/AuthHelmholtzAAI.git`
- Captured HEAD: `d44eacee6c944211594d5acab172bf08a61b8b76`
- Upstream license: MIT

The upstream `AuthHelmholtzAAI` plugin is the stronger implementation reference
for this lane. The Python helper in `research_federation_iam.limesurvey` remains
a small admin-identity planning/helper layer, not a replacement for the PHP
plugin.

Source-backed matrix:

- `docs/LIMESURVEY_SOURCE_SPEC_MATRIX.md`
- `docs/matrices/limesurvey_source_spec_matrix.json`
- Matrix status: `SOURCE_BACKED_MATRIX`

Implemented helper:

- `research_federation_iam.limesurvey.build_admin_user`
- `research_federation_iam.limesurvey.build_access_plan`
- `research_federation_iam.limesurvey.render_admin_user_import_json`
- `research_federation_iam.limesurvey.render_admin_user_import_csv`
- `research_federation_iam.limesurvey.assert_no_survey_response_fields`
- `research_federation_iam.limesurvey.match_required_entitlements`
- `research_federation_iam.limesurvey.derive_local_group`

Connector concerns:

- OIDC or upstream-proxy authentication boundary, depending on deployment.
- Stable subject-key mapping for authenticated survey administrators or users.
- Group/role mapping for survey owners, project teams, and administrators.
- Separation between authenticated research staff access and anonymous or
  pseudonymous participant survey flows.
- Conservative treatment of survey-response data: identity integration must not
  imply collection or processing of response content.

Official-doc alignment:

- LimeSurvey documents administrator user import/export fields such as
  `users_name`, `full_name`, `email`, `lang`, and `password`.
- LimeSurvey permissions are assigned globally or per survey/survey group; this
  helper emits permission notes, not grants.
- LimeSurvey RemoteControl uses the same administration-login permission model,
  so API use is intentionally out of scope for this offline helper.

Proof boundary:

- Offline unit-tested helper only.
- Upstream plugin source is captured for study and future extraction.
- Source-backed feature matrix is derived from the captured plugin source.
- LS-F04/LS-F05 helper alignment is implemented for entitlement matching and
  local group derivation.
- No LimeSurvey runtime validation.
- No survey data model or response-data handling is in scope for this scaffold.
