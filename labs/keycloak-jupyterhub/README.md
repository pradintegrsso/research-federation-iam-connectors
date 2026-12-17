# RFIC-LAB-01: Keycloak + JupyterHub

STATE: SOURCE_ANCHORED_LAB_READY
PROOF_STATE: `source_anchored_lab_ready`

This lab is the first local-runtime harness for the repository. It runs a
synthetic Keycloak realm as an OpenID Connect IdP and a local JupyterHub instance
configured with the package's research-federation helper layer.

It is not a production deployment, not a federation deployment, and not an
official HIFIS, Helmholtz, DFN, eduGAIN, AARC, REFEDS, or Jupyter deployment.

## What This Lab Proves

After smoke tests pass, the lab may claim:

- Keycloak can release synthetic research-federation claims locally.
- JupyterHub can be configured to use those claims through OAuthenticator.
- The RFIC helper layer maps AARC-G069-style entitlements into JupyterHub groups.
- Missing durable subject claims fail closed.
- Keycloak's mandatory OIDC `sub` is not enough for group admission in this lab;
  the lab requires `voperson_id` before translating entitlements into JupyterHub
  groups.
- Group-based admission is configured explicitly, not through `allow_all=True`.

It does not prove:

- production JupyterHub readiness,
- production Keycloak readiness,
- real federation membership,
- compliance with REFEDS / Sirtfi / CoCo,
- any real institutional identity integration.

## Topology

| Service | URL | Purpose |
|---|---|---|
| Keycloak | `http://localhost:8080` | Synthetic IdP and OIDC provider. |
| JupyterHub | `http://localhost:8000` | Local target service using OAuthenticator. |

The Keycloak realm is imported from
`keycloak/realm-export.json`. JupyterHub is built from `jupyterhub/Dockerfile`
so it installs this repository package and the `jupyterhub` optional dependency
extra.

## Synthetic Personas

| Username | Password | Purpose | Expected result |
|---|---|---|---|
| `alice-researcher` | `change-me-local-only` | Research user with project entitlement. | Allowed, maps to `project/team`. |
| `bob-admin` | `change-me-local-only` | Platform admin with admin entitlement. | Allowed, maps to `project_admin`. |
| `carol-expired` | `change-me-local-only` | Expired affiliation. | Not included in allowed group. |
| `dave-no-entitlement` | `change-me-local-only` | Valid subject but no entitlement. | Valid empty entitlement set. |
| `eve-missing-subject` | `change-me-local-only` | Missing federation durable subject (`voperson_id`) while still carrying OIDC `sub`. | Lab group admission fails closed. |

These are public local-test credentials only. They are intentionally synthetic and
must never be reused outside the lab.

## Claims

The realm export emits:

- `sub`
- `preferred_username`
- `email`
- `name`
- `voperson_id`
- `eduperson_scoped_affiliation`
- `eduperson_entitlement`
- `groups`

The entitlement examples use AARC-G069-style syntax:

```text
urn:geant:helmholtz.de:group:project:team#login.helmholtz.de
urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de
```

## Run

```bash
cd labs/keycloak-jupyterhub
docker compose up -d --build --wait
python3 smoke.py --json
docker compose down -v
```

If ports `8080` or `8000` are already in use:

```bash
export RFIC_KEYCLOAK_PORT=18080 RFIC_KEYCLOAK_URL=http://localhost:18080
export RFIC_JUPYTERHUB_PORT=18000 RFIC_JUPYTERHUB_URL=http://localhost:18000
export RFIC_JUPYTERHUB_CALLBACK_URL=http://localhost:18000/hub/oauth_callback
docker compose up -d --build --wait
python3 smoke.py --json
docker compose down -v
```

## Local-Only Configuration

The default client secret is `rfic-local-dev-secret`. It is a synthetic local lab
value, not a real credential. To change it, set `RFIC_JUPYTERHUB_CLIENT_SECRET` and put
the same value in `keycloak/realm-export.json`; changing only one breaks the login.

Do not commit a `.env` file. If you use one locally, keep it outside git.

## Source Anchors

This lab is governed by
`docs/RFIC_LAB_01_KEYCLOAK_JUPYTERHUB_SOURCE_CANON.md`.

Key anchors:

- Keycloak Server Administration Guide.
- Keycloak container documentation.
- JupyterHub Authenticator documentation.
- JupyterHub OAuth explanation.
- OAuthenticator GenericOAuthenticator reference.
- OAuthenticator v17 group-management changelog.
- Jupyter Docker Stacks documentation.

## Stop Conditions

Stop and report instead of continuing if:

- the lab requires a real institutional IdP,
- any real user or tenant identifier would need to be committed,
- OAuthenticator behavior contradicts the v17+ group semantics,
- login can only be made to work by setting `allow_all=True`,
- any notebook, survey, ticket, course, license, lab, clinical, sample, patient,
  result, or report data is touched.
