# RFIC-LAB-04 — LimeSurvey Admin-Identity Runtime Lab

Local-runtime lab that takes the RFIC LimeSurvey admin-identity helper
(`research_federation_iam.limesurvey`) from "offline-tested planning layer" to a
proven round-trip against a real LimeSurvey 6 instance: synthetic federated
claims → admin-user identity record → native LimeSurvey import → verified admin
user in the real database.

Opt-in and **firewalled from the deterministic core** (ROADMAP Principle 6):
`bash validate.sh` never builds or runs this lab.

## Topology

| Component | Where | Hostname |
|---|---|---|
| LimeSurvey 6 (`martialblog/limesurvey:6-apache`) | compose service | `localhost:8088` |
| MariaDB 11 | compose service | internal only |

## What it proves

1. The RFIC helper `build_admin_user` maps synthetic federated claims
   (`voperson_id`, `email`, `name`, …) into a LimeSurvey admin-user identity
   record — `users_name`, `full_name`, `email`, `lang`, empty `password`.
2. That identity record is loaded into a running LimeSurvey 6 via its **native**
   admin user import (`userManagement/importUsers`).
3. The admin user is verified in LimeSurvey's real `lime_users` table
   (`users_name` + `email` present, `full_name` matches).
4. Boundary invariants hold at runtime: the import record carries **no
   survey-response fields** (`assert_no_survey_response_fields`) and **no
   password** is generated or transported.

Proof state on a green run: `local_runtime_tested`.

## Finding — CSV serializer format gap

`research_federation_iam.limesurvey.render_admin_user_import_csv` emits the
LimeSurvey-documented admin-user field subset (`users_name;full_name;email;lang;
password`). LimeSurvey 6's actual native import expects its **fuller export
column layout** (`uid;users_name;password;full_name;parent_id;email;…;lang`). The
lab adapts the RFIC *identity values* into that layout for the runtime import and
records the gap; aligning `render_admin_user_import_csv` with LimeSurvey 6's real
column set is a candidate helper enhancement. The identity mapping itself — the
RFIC value contract — is what this lab proves end-to-end.

## Run it

Deterministic (no Docker — part of `validate.sh`):

```bash
python3 labs/limesurvey-admin-identity/smoke.py --self-test --json
python3 -m pytest tests/test_lab04_limesurvey.py tests/test_limesurvey.py -q
```

Runtime (Docker), from the lab directory:

```bash
cd labs/limesurvey-admin-identity
docker compose up -d --wait
python3 smoke.py --json      # expect ok=true, proof_state=local_runtime_tested
docker compose down -v
```

## Non-claims

- No production or institutional LimeSurvey, IdP, or federation was contacted.
- No survey-response data is read, written, or processed.
- No participant-facing survey flow.
- No RemoteControl mutation (RC is disabled; verification reads the database).
- The upstream `AuthHelmholtzAAI` plugin (MIT, Helmholtz-specific) is captured
  read-only and is **not** what this lab runs; the lab exercises the neutral RFIC
  Python identity helper.

## Teardown

`docker compose down -v` removes containers and volumes.
