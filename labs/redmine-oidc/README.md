# RFIC-LAB-03 — Redmine OIDC Runtime Lab

Local-runtime lab that takes the neutral, Apache-2.0 Redmine OpenID Connect
plugin (`connectors/redmine/generic_scaffold/redmine_research_federation_oidc/`)
from "syntax-checked only" to running inside a real Redmine 6 instance against a
synthetic Keycloak IdP — the founding lane of this repository.

Opt-in and **firewalled from the deterministic core** (ROADMAP Principle 6):
`bash validate.sh` never builds or runs this lab; it only runs the offline
self-test and the plugin's shape/security invariants.

## Topology

| Component | Where | Hostname |
|---|---|---|
| Redmine 6 + the neutral OIDC plugin | `redmine/` Docker build | `redmine.localtest.me:3000` → 127.0.0.1 |
| Keycloak IdP (`v26.8.3`, synthetic realm) | compose service | `keycloak.localtest.me:8080` → 127.0.0.1 |
| PostgreSQL 16 | compose service | internal only |

Keycloak is reachable at the **same URL** from the host browser and from inside
the Redmine container: the host resolves `keycloak.localtest.me` → 127.0.0.1
(mapped port), and a compose network alias resolves it to the Keycloak container
inside the network. That keeps the OIDC issuer consistent across discovery,
browser redirect, and server-side token exchange.

## What it proves (graded)

| Proof state | Meaning |
|---|---|
| `plugin_loaded` | the plugin installs, migrates, and renders its login control in a real Redmine 6 |
| `oidc_wired` | login initiation performs the controller-owned authorization request and redirects to Keycloak |
| `local_runtime_tested` | a full headless authorization-code login establishes a Redmine session and AARC-G069 entitlements sync to `fed-*` Redmine groups |

Synthetic personas (`keycloak/realm-export.json`): `alice-researcher` (group
entitlement → `fed-project-team`), `bob-admin` (role entitlement →
`fed-project_admin`), `carol-no-entitlement` (identity only).

## Run it

Deterministic (no Docker — part of `validate.sh`):

```bash
python3 labs/redmine-oidc/smoke.py --self-test --json
python3 -m pytest tests/test_lab03_redmine_oidc.py tests/test_redmine_generic_scaffold.py -q
```

Runtime (Docker), from the lab directory:

```bash
cd labs/redmine-oidc
docker compose up -d --build --wait
# configure + assert plugin load, then drive the OIDC login:
python3 smoke.py --json
docker compose down -v
```

## Source anchors

- Public Redmine plugin API and controller routing (Redmine plugin guide).
- Controller-owned OIDC authorization-code flow with PKCE/state/nonce and JWKS
  ID-token verification. This deliberately avoids Rack middleware insertion,
  because Redmine 6 / Rails 7.2 freezes the middleware stack before plugins
  finish loading.
- AARC-G069 entitlement → group mapping (RFIC claim parser + the plugin's
  `group_sync`).
- Keycloak as the synthetic OIDC provider (reuses the RFIC-LAB-01 realm pattern).

## Non-claims

- No production or institutional Redmine, IdP, or federation was contacted.
- No managed production group synchronization.
- No issue, project, wiki, or repository content is read or written.
- No Sirtfi / REFEDS certification, no production OIDC readiness.
- The neutral plugin remains unofficial and unaffiliated with any federation
  operator.

## Teardown

`docker compose down -v` removes containers and volumes. No secrets or signing
material are written back to the repository.
