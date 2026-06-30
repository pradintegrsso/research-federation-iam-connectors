# RFIC-LAB-01 Source Canon: Keycloak + JupyterHub

STATE: CURRENT
AUTHORITY: REPO_LOCAL
LAST_VERIFIED: 2026-06-30
SCOPE: Official-source seed for the first local-runtime lab.

This canon captures the official documentation surfaces that should govern
`RFIC-LAB-01-KEYCLOAK-JUPYTERHUB`. It is intentionally narrow: the lab should
prove local OIDC login and claim/group/entitlement mapping between Keycloak and
JupyterHub, without claiming production readiness or federation membership.

## Source Anchors

| ID | Surface | Official source | Use in RFIC-LAB-01 |
|---|---|---|---|
| KC-01 | Keycloak feature/protocol baseline | [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) | Confirms Keycloak supports OIDC, OAuth 2.0, SAML, identity brokering, user federation, users, roles, clients, and admin configuration. |
| KC-02 | Keycloak container runtime | [Running Keycloak in a container](https://www.keycloak.org/server/containers) | Governs the Docker image and local container runtime pattern. |
| KC-03 | Keycloak Docker quickstart | [Keycloak Docker getting started](https://www.keycloak.org/getting-started/getting-started-docker) | Governs the first local realm/user/client setup approach. |
| KC-04 | Keycloak protocol mappers / token claims | [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) | Governs how realm/client roles, groups, and custom claims are added to tokens. |
| KC-05 | Keycloak groups / roles | [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) | Governs synthetic user group membership and role assignment. |
| JH-01 | JupyterHub authentication model | [JupyterHub Authenticators](https://jupyterhub.readthedocs.io/en/stable/reference/authenticators.html) | Confirms Authenticator is the mechanism for authorizing users into the Hub and notebook servers. |
| JH-02 | JupyterHub OAuth model | [JupyterHub and OAuth](https://jupyterhub.readthedocs.io/en/stable/explanation/oauth.html) | Captures the nested OAuth model: JupyterHub internal OAuth plus external IdP OAuth when OAuthenticator is used. |
| JH-03 | JupyterHub Docker quickstart | [Install JupyterHub with Docker](https://jupyterhub.readthedocs.io/en/stable/tutorial/quickstart-docker.html) | Governs the local Docker deployment limitations: Hub image is only the Hub and needs configuration / single-user components. |
| OA-01 | OAuthenticator general setup | [OAuthenticator general setup](https://oauthenticator.readthedocs.io/en/latest/tutorials/general-setup.html) | Governs registering an OAuth2 app, callback URL, client id/secret, and authenticator configuration. |
| OA-02 | GenericOAuthenticator reference | [GenericOAuthenticator API reference](https://oauthenticator.readthedocs.io/en/latest/reference/api/gen/oauthenticator.generic.html) | Governs `allowed_groups`, `allowed_users`, `allowed_scopes`, and `auth_state_groups_key`-dependent group behavior. |
| OA-03 | OAuthenticator v17 group behavior | [OAuthenticator changelog 17.0](https://oauthenticator.readthedocs.io/en/latest/reference/changelog.html#id66) | Captures the breaking behavior that `allowed_groups` / `admin_groups` require `manage_groups=True`, and that `claim_groups_key` was deprecated in favor of `auth_state_groups_key`. |
| DS-01 | Jupyter Docker Stacks | [Jupyter Docker Stacks documentation](https://jupyter-docker-stacks.readthedocs.io/en/latest/) | Candidate single-user server image family if the lab uses DockerSpawner or a derived JupyterHub image. |

## Design Implications

1. **Use Keycloak as the first lab IdP.** It is officially documented for OIDC,
   OAuth 2.0, SAML, identity brokering, users, roles, groups, and clients.
2. **Use OIDC first.** RFIC's JupyterHub lane already targets an
   OAuthenticator-compatible helper shape; SimpleSAMLphp/SAML belongs in a later
   lab.
3. **Treat JupyterHub as both OAuth provider and OAuth client.** JupyterHub uses
   OAuth internally; when OAuthenticator is used, JupyterHub is also a client of
   the external IdP. The lab receipt must describe both layers.
4. **Configure group handling explicitly.** For OAuthenticator 17+, group-based
   admission or admin authorization must be paired with `manage_groups=True` and
   group extraction through `auth_state_groups_key`.
5. **Do not rely on `allow_all=True` for proof.** The useful proof is claim and
   group mapping, not merely successful login.
6. **Separate IdP claims from JupyterHub groups.** Keycloak token claims should be
   mapped into JupyterHub auth state before JupyterHub group admission is asserted.
7. **Keep the lab self-contained.** Realm exports, synthetic users, client config,
   and smoke scripts should be reproducible locally and must not contain real
   federation data.

## Required Synthetic Personas

| Persona | Purpose | Expected outcome |
|---|---|---|
| `alice-researcher` | Normal researcher with valid durable subject and project entitlement. | Login allowed; mapped to researcher group. |
| `bob-admin` | Platform admin with valid durable subject and admin entitlement/group. | Login allowed; mapped to admin group if configured. |
| `carol-expired` | Former/expired affiliation or blocked group. | Login denied or mapped to no-access state. |
| `dave-no-entitlement` | Valid identity but no recognized entitlement. | Login behavior follows explicit allow policy; entitlement parser returns valid empty set. |
| `eve-missing-subject` | Missing durable subject claim. | Helper layer fails closed; no automatic provisioning. |

## Required Claims

Minimum local test claim set:

- `sub`
- `voperson_id` or a synthetic equivalent mapped to RFIC's durable subject
- `email`
- `name` / `display_name`
- `eduperson_scoped_affiliation`
- `eduperson_entitlement` or `entitlements`
- a Keycloak group or role claim that can be mapped into JupyterHub groups

The lab may use a Keycloak mapper to emit AARC-G069-style entitlement strings as
a custom token or UserInfo claim. The mapper configuration must be documented in
the realm export or setup script.

## EP Seeds

### EP-01 — Source-anchored lab spec

Create `labs/keycloak-jupyterhub/README.md` describing topology, ports,
containers, synthetic users, claims, non-claims, and teardown.

Acceptance:

- Mentions all source anchors above.
- Names the proof state as `local_runtime_tested` only after smoke passes.
- Explicitly says no production IdP, federation, or target app was contacted.

### EP-02 — Keycloak realm export

Create a reproducible Keycloak realm export with synthetic users, groups/roles,
client, redirect URI, and token/userinfo claim mappers.

Acceptance:

- No real identifiers.
- No real secrets.
- Realm name is synthetic and public-safe.
- Claims include at least one valid AARC-G069-style entitlement.

### EP-03 — JupyterHub lab config

Create a JupyterHub configuration using GenericOAuthenticator or an equivalent
documented OAuthenticator path.

Acceptance:

- Uses explicit client id/secret environment variables.
- Does not commit live secrets.
- Does not use `allow_all=True` as the proof condition.
- If `allowed_groups` or `admin_groups` are used, sets `manage_groups=True` and
  configures `auth_state_groups_key`.

### EP-04 — Smoke script

Create a local smoke script that verifies service health, OIDC discovery,
expected claims, and JupyterHub login-path readiness.

Acceptance:

- Script can run without external federation contact.
- Script never prints client secrets.
- Script produces machine-readable output.

### EP-05 — Runtime tests

Add tests for realm/config shape and helper behavior.

Acceptance:

- Missing durable subject fails closed.
- Unknown entitlement namespace is ignored.
- Valid AARC-G069 entitlement maps to expected group/role plan.
- JupyterHub group config invariants are tested.

### EP-06 — Lab receipt

Create a receipt after a successful local run.

Acceptance:

- Records exact commands and versions.
- Records source anchors.
- Records proof state and non-claims.
- Does not claim production readiness.

## Stop Conditions

Stop and report instead of continuing if:

- The lab requires a real institutional IdP.
- A real user, email, tenant, federation entityID, or secret would need to be
  committed.
- The OAuthenticator version installed in the lab contradicts the v17+ group
  semantics captured here.
- JupyterHub login can only be made to work by setting `allow_all=True` without
  proving claim/group extraction.
- The implementation starts reading notebook, survey, ticket, course, license,
  or lab data.

