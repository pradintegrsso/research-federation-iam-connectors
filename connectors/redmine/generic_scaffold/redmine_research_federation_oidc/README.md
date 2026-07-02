# Redmine Research Federation OIDC (generic scaffold)

Status: `generic_scaffold_local_runtime_tested`

A neutral, original Apache-2.0 Redmine 6 plugin that authenticates users against
an OpenID Connect research-federation provider (authorization-code flow with
PKCE) and maps AARC-G069 group entitlements onto managed Redmine groups.

For provenance, neutralization choices, and the preserved security invariants,
see [`NEUTRALIZATION_NOTES.md`](NEUTRALIZATION_NOTES.md) in this directory.

## What it is

- **Plugin identifier / directory name:** `redmine_research_federation_oidc` (this
  must match both the `plugins/` path and the registered plugin symbol).
- **Controller-owned authorization-code flow** with **PKCE (S256)**, `state`, and
  `nonce` held in the Redmine session — deliberately **not** an OmniAuth
  Rack-middleware design. (The middleware approach was rearchitected out during
  runtime testing because Redmine 6 / Rails 7.2 freezes the middleware stack
  before plugins finish loading.)
- **ID tokens are JWKS-verified (RS256)**, with issuer and audience checked;
  UserInfo claims are merged for federation attributes.
- **Durable federated-subject linking:** adds a `users.oidc_identifier` column
  (unique index) so a returning user re-links to the same Redmine account even
  across email changes.
- **AARC-G069 group sync** into managed-prefix Redmine groups only (default
  prefix `fed-`); unmanaged local groups are never touched.
- Requires **Redmine >= 6.0.0**.

This is one of two Redmine scaffolds in the lane. This `generic_scaffold/` is
**original Apache-2.0 work**; it is **not** the differently-licensed
`source_scaffold/redmine_helmholtz_oidc/` reference tree.

## Install

1. Copy this directory into your Redmine install as
   `REDMINE_ROOT/plugins/redmine_research_federation_oidc`.
2. From `REDMINE_ROOT`, run `bundle install`. Redmine auto-loads each
   `plugins/*/Gemfile`; this plugin's only added dependency is the `jwt` gem
   (pinned `~> 2.7`).
3. Run the plugin migration (adds the `users.oidc_identifier` column and its
   unique index):
   ```bash
   RAILS_ENV=production bundle exec rake redmine:plugins:migrate
   ```
4. Restart the Redmine server process (Passenger / Puma / etc.).

Configuration is **two-part**:

- **(a) Plugin settings** — *Administration → Plugins → Configure*.
- **(b) Client credentials** — `RESEARCH_FEDERATION_*` **environment variables**
  at the process/container level, so deployment secrets stay out of source
  control.

The plugin ships **disabled by default** (`enabled = false`); nothing happens
until an operator enables it and supplies the issuer plus the client environment
variables. Even with the admin form filled in and `enabled` checked, login
initiation raises `missing client id` / `missing redirect uri` until the env vars
are set.

> These steps are the standard Redmine plugin sequence. Only the containerized
> lab path (`labs/redmine-oidc/`) has a runtime receipt; a bare-metal install has
> not been separately runtime-exercised.

## Configuration — plugin settings

Set under *Administration → Plugins → Configure*. Neutral defaults:

| Setting | Default | Meaning |
|---|---|---|
| `enabled` | `false` | Master on/off for the federation login. |
| `issuer` | *(empty)* | OIDC issuer URL. No provider is baked in. Discovery resolves endpoints from this URL. |
| `entitlement_namespace` | `example.org` | The AARC-G069 `urn:geant:<NAMESPACE>:group:...` namespace for your federation. |
| `auto_registration` | `false` | Just-in-time provisioning of new users. Off by default. |
| `allowed_domains` | *(empty)* | Comma-separated email-domain allow-list for JIT. Empty = allow all. |
| `sync_groups` | `true` | Sync managed-prefix Redmine groups from entitlements. |
| `managed_group_prefix` | `fed-` | Prefix identifying groups this plugin may create/join/remove. |

`issuer`, `client_id`, `client_secret`, and `redirect_uri` are **not** admin-UI
fields. `issuer` may be set as a plugin setting **or** via the
`RESEARCH_FEDERATION_ISSUER` env fallback — the **plugin setting is checked first
and wins if non-empty**; the env var is a fallback only. `client_id`,
`client_secret`, and `redirect_uri` are **env-only**.

## Configuration — client credentials (environment variables)

| Variable | Required | Meaning |
|---|---|---|
| `RESEARCH_FEDERATION_CLIENT_ID` | yes | OIDC client id. |
| `RESEARCH_FEDERATION_CLIENT_SECRET` | optional | Client secret. Empty means the token exchange skips HTTP Basic auth (public/PKCE client). |
| `RESEARCH_FEDERATION_REDIRECT_URI` | yes | Callback URL registered with the provider. |
| `RESEARCH_FEDERATION_ISSUER` | optional | Fallback for the `issuer` setting. |
| `RESEARCH_FEDERATION_ENABLED` | optional | ORs with the `enabled` setting. |
| `RESEARCH_FEDERATION_AUTO_REGISTRATION` | optional | ORs with the `auto_registration` setting. |

Example (**placeholder values only — not defaults, replace every value**):

```bash
# example only — replace with your federation's real values
RESEARCH_FEDERATION_ISSUER=https://login.example-federation.org/oauth2/
RESEARCH_FEDERATION_CLIENT_ID=your-client-id
RESEARCH_FEDERATION_CLIENT_SECRET=your-client-secret
RESEARCH_FEDERATION_REDIRECT_URI=https://redmine.example.org/auth/research_federation/callback
```

## OIDC provider expectations

- The provider must publish a standard discovery document at
  `{issuer}/.well-known/openid-configuration`; the plugin reads the
  authorization, token, userinfo, and JWKS endpoints from discovery rather than
  hand-pinned URLs.
- The discovered document's `issuer` must **exactly match** the configured
  issuer (the plugin raises `issuer mismatch` otherwise).
- ID tokens must be **RS256**-signed and verifiable against the provider JWKS;
  the audience must equal the configured `client_id`, and the issuer must match.
- The provider must support **PKCE (S256)** and the authorization-code flow. The
  callback route accepts both `GET` and `POST` because IdP `response_mode`
  varies.
- For group sync, the provider must emit **AARC-G069** entitlement values
  (`urn:geant:<NAMESPACE>:group:...#<AUTHORITY>` form) in a claim the plugin
  reads (`eduperson_entitlement` / `entitlements`).

## Security posture

*(This describes the posture of the scaffold as tested locally; it is not a
certification or a production guarantee.)*

- PKCE (S256), an unguessable `state`, and a `nonce` are generated per login and
  stored in the Redmine session. `state` is compared with a **constant-time**
  comparison; a `nonce` mismatch is rejected.
- Login initiation is **POST-only** (avoids the login-CSRF class); no Rack
  middleware stack mutation is performed.
- ID-token verification **pins RS256** (no `none` / algorithm confusion) and
  checks audience and issuer.
- JIT account provisioning is **off by default** and, when enabled, is
  additionally gated by the `allowed_domains` allow-list. Provisioned accounts
  receive a **generated password** — no federation-derived or persisted secret.
- **No OAuth tokens** (`access_token` / `id_token`) are written to any Redmine
  model; they are consumed transiently.

## Group sync (AARC-G069)

- Entitlements matching the configured `entitlement_namespace` are mapped to
  Redmine groups named with the managed prefix (default `fed-`).
- Sync is **managed-prefix-only**: the plugin only adds/removes membership for
  groups matching the prefix; hand-created or unrelated Redmine groups are never
  touched.
- The entitlement namespace is operator-configurable and **regex-escaped** before
  matching. The neutral scaffold default is `example.org` (not any real
  federation namespace).

## Proof boundary and non-claims

**Proof state:** `local_runtime_tested` (behavior) / `DEMONSTRATED` (dependency
resolution). Runtime-tested only in the repository's `labs/redmine-oidc/` against
Redmine 6, PostgreSQL 16, and a synthetic Keycloak realm (`jwt` 2.10.3 resolved),
covering login, durable-subject linking, and AARC-G069 group sync for a synthetic
user (`alice-researcher` → `fed-project-team`). Dependency/Gemfile resolution is
graded `DEMONSTRATED`; behavior is `local_runtime_tested` — the two are kept
distinct and are **not** collapsed into "validated".

**This is not a production-validated Redmine plugin package.**

- No production or institutional Redmine, IdP, or federation was contacted.
- No managed production group synchronization is claimed.
- No issue / project / wiki / repository content was read or written.
- No Sirtfi, REFEDS, eduGAIN, DFN, HIFIS, or Helmholtz affiliation or
  certification is claimed.
- The neutral plugin remains unofficial and unaffiliated.

This plugin is **unofficial** and **not affiliated** with AARC, GÉANT, eduGAIN,
REFEDS, HIFIS, Helmholtz, KIT, or any federation operator, and is not a fork of
or compatible replacement for `hifis-net/redmine_helmholtz_oidc`.

See the repository [DISCLAIMER](../../../../DISCLAIMER.md).
