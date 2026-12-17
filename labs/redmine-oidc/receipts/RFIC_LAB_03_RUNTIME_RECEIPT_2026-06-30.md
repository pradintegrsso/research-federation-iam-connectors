# RFIC-LAB-03 Runtime Receipt -- 2026-06-30

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
SCOPE: Redmine OIDC plugin runtime lab -- proof record.

## Proof State

| Layer | State | Evidence |
|---|---|---|
| Lab harness (build + boot) | `local_runtime_tested` | clean-volume compose run: Redmine 6, PostgreSQL 16, and Keycloak 26.3 booted healthy |
| Plugin OIDC dependency compatibility | `DEMONSTRATED` | plugin Gemfile resolved in Redmine 6 / Rails 7.2; `jwt` 2.10.3 installed; image built successfully |
| Redmine login | `local_runtime_tested` | POST-only login initiation redirected to Keycloak, callback completed, `/my/account` returned authenticated Redmine session |
| Durable account linking | `local_runtime_tested` | synthetic user `alice-researcher` created with non-null `oidc_identifier` |
| AARC-G069 group sync | `local_runtime_tested` | `urn:geant:example.org:group:project:team#login.example.org` mapped to Redmine group `fed-project-team`; membership persisted |

Current smoke output, from a fresh volume:

```json
{
  "ok": true,
  "proof_state": "local_runtime_tested",
  "steps": {
    "db_proof": {
      "expected_group": "fed-project-team",
      "expected_group_membership": true,
      "user_with_durable_subject": true
    },
    "group_sync_proven": true,
    "local_runtime_tested": true,
    "oidc_discovery_reachable": true,
    "oidc_wired": true,
    "plugin_loaded": true
  }
}
```

## What Changed During Runtime Validation

Runtime validation first surfaced a real Redmine 6 / Rails 7.2 defect:

```text
FrozenError: can't modify frozen Array
```

Root cause: the neutral plugin registered OmniAuth as Rack middleware at
plugin-load time. Redmine 6 loads plugins after Rails freezes the middleware
stack, so the plugin could not boot.

The plugin was rearchitected to avoid mutating the app middleware stack:

- `/auth/research_federation` is now a Redmine controller route, POST-only.
- The controller drives the authorization-code flow directly.
- PKCE, state, and nonce are stored in the Redmine session.
- ID tokens are verified against the provider JWKS with audience and issuer
  checks.
- UserInfo claims are merged for federation attributes such as
  `eduPersonEntitlement`.
- Redmine session establishment uses `logged_user=`, the application-controller
  helper available to plugin controllers.
- Redmine 6 email lookup uses the `EmailAddress` association rather than the
  old direct `users.mail` assumption.

The lab realm was also neutralized to `example.org` so the generic scaffold's
default entitlement namespace is exercised without a hidden federation-specific
override.

## Reproduce

```bash
cd labs/redmine-oidc
docker compose down -v
docker compose build
docker compose up -d
python3 smoke.py --json
docker compose down -v
```

Expected result: `ok=true`, `proof_state=local_runtime_tested`,
`group_sync_proven=true`.

## Non-Claims

- No production or institutional Redmine, IdP, or federation was contacted.
- No managed production group synchronization is claimed.
- No issue / project / wiki / repository content was read or written.
- No Sirtfi, REFEDS, eduGAIN, DFN, HIFIS, or Helmholtz affiliation or
  certification is claimed.
- The neutral plugin remains unofficial and unaffiliated.
