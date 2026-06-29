# JupyterHub Connector Lane

Status: `package_shaped_helper_offline_tested`

This lane materializes a JupyterHub/OAuthenticator integration pattern that
uses the common claim parser for entitlement and group extraction. It is now a
first-class package module at `src/research_federation_iam/jupyterhub.py`,
matching the other connector lanes.

Expected behavior:

- Explicit OIDC scope configuration.
- Username selection from a durable federation subject.
- Group extraction from AARC-G069-style entitlements.
- Optional admin-group or admin-entitlement mapping.
- Explicit JupyterHub 5 admission posture (`allow_all` or `allowed_groups`),
  never accidental implicit access.

Current state:

- Common entitlement parser is implemented under `src/`.
- JupyterHub-specific helper code is now a package module at
  `src/research_federation_iam/jupyterhub.py`.
- `connectors/jupyterhub/research_federation_jupyterhub.py` is a thin
  backwards-compatibility shim that re-exports the package surface, so the
  historical import path keeps working.
- Offline tests cover username selection, group extraction, admission helper
  behavior, and conservative config rendering.
- No JupyterHub runtime test has been executed in this repo. The proof boundary
  is unchanged: pure functions are the contract, the `oauthenticator`
  subclass stays optional, and nothing here contacts a live JupyterHub.
- The optional runtime dependencies are packaged behind the `jupyterhub` extra:
  `python3 -m pip install "research-federation-iam-connectors[jupyterhub]"`.
  Base installs stay dependency-free.

## Usage Shape

Import from the package: `from research_federation_iam.jupyterhub import ...`
(or `from research_federation_iam import groups_from_auth_state, ...` for the
top-level re-exports). The module is intentionally small:

- `groups_from_auth_state(auth_state)` can be used as
  `auth_state_groups_key`.
- `username_from_user_info(user_info)` mirrors the subclass
  `user_info_to_username` behavior.
- `build_config_snippet()` renders a conservative example that requires explicit
  `allowed_groups` or explicit `allow_all`.

The optional `ResearchFederationOAuthenticator` subclass imports
`GenericOAuthenticator` only when `oauthenticator` is installed.

See also: `docs/JUPYTERHUB_OPTIONAL_RUNTIME.md`.
