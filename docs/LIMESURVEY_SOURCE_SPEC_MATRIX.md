# LimeSurvey Source Spec Matrix — AuthHelmholtzAAI

Status: `SOURCE_BACKED_MATRIX`

Source scaffold:

- Path: `connectors/limesurvey/upstream_source/AuthHelmholtzAAI/`
- Upstream: `https://codebase.helmholtz.cloud/hifis/cloud/si/services/limesurvey/AuthHelmholtzAAI.git`
- Captured HEAD: `d44eacee6c944211594d5acab172bf08a61b8b76`
- License: MIT

This matrix describes what the captured upstream plugin actually implements. It
is not a runtime validation claim and not a recommendation to deploy the plugin
unchanged.

## Feature Matrix

| ID | Surface | Upstream Evidence | Behavior | Helper Coverage | Boundary |
|---|---|---|---|---|---|
| LS-F01 | OIDC client settings | `oidc_issuer`, `oidc_client_id`, `oidc_client_secret`, `oidc_redirect_uri`, `oidc_http_proxy` | Configures `Jumbojett\\OpenIDConnectClient` from plugin settings. | Not covered. | No client secrets in this repo. |
| LS-F02 | OIDC login flow | `afterLoginFormSubmit`, `beforeLogin`, `newUserSession` | Initiates OIDC auth, stores access token in Yii session, retrieves configured user-info claims. | Not covered. | No live OIDC flow validation. |
| LS-F03 | Claim configuration | `authuser_id`, `authuser_entitlements`, `authuser_display_name`, `authuser_email`, `authuser_email_verified`, `authuser_email_dummy` | Allows local mapping of identifier, entitlement, display name, and email claims. | Covered by `build_admin_user` with `LimeSurveyAdminClaimConfig` (identifier/display-name/email claims plus verified-claim dummy-email substitution). | Helper is generic, not plugin-config aware. |
| LS-F04 | Entitlement authorization | `required_entitlements` + `array_intersect` | Required entitlements are compared after stripping the `#authority` suffix from user entitlements. ANY matching entitlement grants login. | Covered by `match_required_entitlements`. | Pure Python only; no login or token handling. |
| LS-F05 | Local LimeSurvey group derivation | `substr(stristr($matchingEntitlement, ":group:"), 7)` | Local group names are derived from matched required entitlement strings after `:group:`. | Covered by `derive_local_group`. | Differs from the repo-wide default group naming helper. |
| LS-F06 | JIT user creation | `auto_create_user`, `createUser` | Can create a local LimeSurvey user, generate a random password, and optionally assign global survey-create permission. | Planning helper coverage: `plan_admin_provisioning` proposes whether a JIT create would occur, with `grant_survey_create` as an explicit default-off planning flag. No password is generated. | Helper does not mutate LimeSurvey. |
| LS-F07 | Group creation and reflection | `createUserGroups`, `reflectUserInGroups` | Creates local groups, adds user to matched groups, removes user from non-matching groups. | Planning helper coverage: `plan_group_reflection` derives planned add-to / remove-from local groups from matched entitlements. | Runtime mutation not implemented. |
| LS-F08 | Soft deprovisioning | `deprovision_user`, `afterFailedLoginAttempt`, `deprovisionUser` | Failed/unauthorized existing users can be moved to a configured Unauthorized Users group. | Planning helper coverage: `plan_soft_deprovisioning` proposes moving the existing admin user to a configured Unauthorized Users group (never deletes). | Requires explicit deprovision policy if ported. |
| LS-F09 | RemoteControl / LSRC2 token auth | `allow_remote_control_auth`, `remoteControlLogin`, username `access_token` | RemoteControl can authenticate by using the supplied password field as an OIDC access token. | Not covered. | Security-sensitive; do not port casually. |
| LS-F10 | Logout token revocation | `revoke_oauth_token`, `beforeLogout`, `revokeToken` | Can revoke the access token during logout and request single-logout scope. | Not covered. | No token handling in this repo. |
| LS-F11 | Theme permission assignment | `auto_assign_themes`, `assignThemes` | Grants read permission to themes whose names are prefixed with the user's group name. | Not covered. | Theme permissions are local LimeSurvey policy. |
| LS-F12 | Version compatibility | `config.xml`, README | Declares LimeSurvey 3.0, 4.0, 5.0, 6.0 compatibility; README gives minimum API versions. | Not covered. | No LimeSurvey runtime matrix test. |

## Design Implications

1. The prior generic Python helper is useful only as a planning/import layer.
   The actual upstream plugin proves a richer operational model.
2. LimeSurvey group naming should not automatically reuse the repo-wide default
   `entitlement_to_group_name` output. The plugin strips the authority suffix
   and derives local group names from the matched required-entitlement string.
3. RemoteControl access-token authentication and logout token revocation are
   security-sensitive surfaces. They need explicit proof boundaries before any
   reusable helper is extracted.
4. Soft deprovisioning is an important governance pattern: absence of current
   authorization does not delete the local user; it can move the user into a
   dedicated group.
5. LS-F04/LS-F05 are now implemented as pure Python helper functions:
   entitlement matching and local group derivation with tests, still with no
   live LimeSurvey mutation.
6. LS-F03 admin claim mapping is configurable via `LimeSurveyAdminClaimConfig`
   (identifier / display-name / email claims plus verified-claim dummy-email
   substitution), with the password always empty.
7. LS-F06/LS-F07/LS-F08 now have planning-helper coverage: `plan_admin_provisioning`,
   `plan_group_reflection`, and `plan_soft_deprovisioning` emit plan objects only.
   They generate no password, create/delete no user, and mutate no group — the
   mutation and security boundaries in the matrix are unchanged.

## Non-Claims

- No live LimeSurvey instance was contacted.
- No plugin deployment was performed.
- No OIDC client secret, access token, or survey response data is present.
- No claim is made that this source scaffold is a public-ready fork.
