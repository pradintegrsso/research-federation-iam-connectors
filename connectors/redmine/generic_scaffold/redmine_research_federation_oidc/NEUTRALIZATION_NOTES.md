# Redmine Research Federation OIDC — Neutralization Notes / Source Map

## What this is

`redmine_research_federation_oidc` is an **original, neutral** Redmine OpenID
Connect plugin scaffold. It expresses two public patterns:

1. The public Redmine plugin API (`Redmine::Plugin.register`, view hooks,
   settings partials, migrations, locales).
2. The public **AARC-G069** entitlement format
   (`urn:geant:<NAMESPACE>:group:<GROUP>[:role=<ROLE>]#<AUTHORITY>`) for mapping
   federation group entitlements onto Redmine groups.

It is licensed under the repository's **Apache License 2.0** (see the repo
`LICENSE`). It is original work in this repository; no `NOTICE` entry is required
for it.

## Provenance and boundary

- This scaffold was authored fresh. It is **not** a copy, fork, or mechanical
  find/replace of any upstream-licensed source.
- In particular, it is **not** derived from the provenance-preserved extraction
  under `connectors/redmine/source_scaffold/redmine_helmholtz_oidc/`, which
  carries its own upstream license (recorded in the repository `NOTICE`). That
  source scaffold was read only to understand the shape of the public pattern;
  no upstream comment text or non-trivial upstream code block was copied here.
- This plugin is **unofficial** and **not affiliated** with AARC, GÉANT,
  eduGAIN, REFEDS, HIFIS, Helmholtz, KIT, or any federation operator. It does not
  claim to be a fork of, or compatible replacement for, the
  `hifis-net/redmine_helmholtz_oidc` project.

## Neutralization choices

Every federation-specific value in the reference pattern is expressed here as an
operator-configured setting with a neutral, documented default:

| Concern | Neutral default | Configured via |
|---|---|---|
| Plugin id / name | `redmine_research_federation_oidc` / "Redmine Research Federation OIDC" | fixed (neutral) |
| Author / URL | "Research Federation IAM Connectors contributors" / neutral example URL | fixed (neutral) |
| OIDC issuer | none baked in (empty) | `issuer` setting, falling back to `RESEARCH_FEDERATION_ISSUER`; an EXAMPLE issuer is shown only in the settings view, clearly marked as an example |
| Entitlement namespace | `example.org` placeholder | `entitlement_namespace` setting; the group-sync regex is built from this value |
| Managed group prefix | `fed-` | `managed_group_prefix` setting |
| Provider name | `:research_federation` | fixed (neutral) |
| Client credentials | none baked in | `RESEARCH_FEDERATION_CLIENT_ID` / `..._SECRET` / `..._REDIRECT_URI` env vars |

## Security invariants preserved (re-authored, not copied)

- Login initiation is **POST-only** to avoid the login-CSRF class associated
  with CVE-2015-9284; the login control is a POST form carrying the CSRF token,
  never a link or server redirect.
- The authorization-code flow is owned by the Redmine controller rather than
  inserted as Rack middleware. This is required for Redmine 6 / Rails 7.2,
  where the middleware stack is frozen before Redmine plugins finish loading.
- **PKCE**, **state**, and **nonce** are generated and checked by the plugin.
- Endpoints are **discovery-authoritative**; URLs are not pinned by hand.
- ID tokens are verified against the provider JWKS with issuer and audience
  checks before UserInfo claims are merged.
- Group synchronization only ever creates, joins, or removes groups carrying the
  **managed prefix**; unmanaged local groups are never touched.
- Just-in-time provisioning is **gated** by the `auto_registration` setting (and
  by the optional `allowed_domains` allow-list), and defaults to **off**.

## Proof boundary

- Runtime-tested in `labs/redmine-oidc/` against Redmine 6, PostgreSQL 16, and a
  synthetic Keycloak realm. Proof state: `local_runtime_tested` for login,
  durable subject linking, and AARC-G069 group sync in the local lab.
- No production Redmine, institutional IdP, real federation, or managed
  production group synchronization is claimed.
- No secrets, client IDs, tenant IDs, issuer URLs, or deployment-specific values
  are stored in this lane.

## File map

- `init.rb` — plugin registration + neutral default settings.
- `lib/redmine_research_federation_oidc.rb` — OIDC discovery, authorization URL,
  token exchange, and ID-token verification helpers.
- `lib/redmine_research_federation_oidc/group_sync.rb` — AARC-G069 → Redmine group mapping (namespace from config).
- `lib/redmine_research_federation_oidc/hooks.rb` — login-page view hooks.
- `app/controllers/research_federation_oidc_controller.rb` — login start,
  callback / failure handling, account linking, optional JIT.
- `app/views/hooks/_research_federation_oidc_login_button.html.erb` — POST login control.
- `app/views/hooks/_research_federation_oidc_head.html.erb` — neutral button styling.
- `app/views/settings/_research_federation_oidc_settings.html.erb` — settings UI.
- `config/routes.rb` — POST login + callback + failure routes.
- `config/locales/en.yml`, `config/locales/de.yml` — neutral locales.
- `db/migrate/001_add_oidc_identifier_to_users.rb` — durable subject identifier column.
- `Gemfile` — JWT dependency declaration for local token verification.
