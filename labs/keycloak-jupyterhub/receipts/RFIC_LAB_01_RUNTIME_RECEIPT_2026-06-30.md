# RFIC-LAB-01 Runtime Receipt — Keycloak + JupyterHub

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
DATE: 2026-06-30
PROOF_STATE: `local_runtime_tested`

## Scope

This receipt records a local Docker runtime smoke for the RFIC Keycloak +
JupyterHub lab.

The test used:

- synthetic Keycloak realm `rfic-lab`,
- synthetic users only,
- local JupyterHub configured with OAuthenticator,
- RFIC claim and entitlement helpers installed into the JupyterHub image.

No real federation, production IdP, production JupyterHub, institutional tenant,
or user data was contacted.

## Commands

```bash
cd research_federation_iam_connectors
python3 -m json.tool labs/keycloak-jupyterhub/keycloak/realm-export.json
python3 labs/keycloak-jupyterhub/smoke.py --self-test --json
bash validate.sh

cd labs/keycloak-jupyterhub
docker compose down -v --remove-orphans
docker compose up -d --build
python3 smoke.py --json
docker compose down -v --remove-orphans
```

## Runtime Result

`smoke.py --json` returned:

```json
{
  "schema": "RFIC_LAB_01_SMOKE_RESULT_V1",
  "mode": "runtime",
  "ok": true,
  "proof_state": "local_runtime_tested"
}
```

Checked surfaces:

- Keycloak OIDC discovery endpoint present.
- Keycloak token endpoint present.
- Keycloak UserInfo endpoint present.
- JupyterHub `/hub/login` path ready.
- `alice-researcher` maps to `project/team`.
- `bob-admin` maps to `project_admin`.
- `dave-no-entitlement` maps to an empty group set.
- `eve-missing-subject` has OIDC `sub` but no `voperson_id`; group admission
  fails closed as intended.

## Source Anchors

The lab was seeded by:

- `docs/RFIC_LAB_01_KEYCLOAK_JUPYTERHUB_SOURCE_CANON.md`

The source canon points to official Keycloak, JupyterHub, OAuthenticator, and
Jupyter Docker Stacks documentation.

## Non-Claims

This receipt does not claim:

- production Keycloak readiness,
- production JupyterHub readiness,
- official HIFIS / Helmholtz / DFN / eduGAIN validation,
- federation membership,
- certified OIDC or SAML relying-party status,
- notebook server data access,
- any survey, ticket, course, license, lab, clinical, sample, patient, result, or
  report data handling.

## Boundary Notes

The lab uses public synthetic local credentials and a public local-only client
secret value for reproducibility. They are not real credentials and must not be
reused outside this lab.

Raw runtime JSON is not committed by default; `.gitignore` excludes
`receipts/*.runtime.json`.
