# RFIC-LAB-04 Runtime Receipt — 2026-06-30

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
SCOPE: LimeSurvey admin-identity runtime lab — proof record.

## Proof state

| Layer | State | Evidence |
|---|---|---|
| RFIC admin-identity mapping → real LimeSurvey 6 admin user | `local_runtime_tested` (DEMONSTRATED) | clean-volume `docker compose up` → `smoke.py --json` → `ok=true`; admin user verified in the live `lime_users` table |
| Survey-response + no-password boundary | `DEMONSTRATED` | `assert_no_survey_response_fields` on the import record; `password_empty=true` every run |

Verified twice, including a clean-volume rebuild (fresh LimeSurvey install):

```
ok: true
proof_state: local_runtime_tested
admin_login: true
import_detail: importUsers status=200
user_in_limesurvey_db: true
full_name_matches: true
helper_record: users_name=frieda-admin, email=frieda-admin@example.org, password_empty=true
```

## What is proven

1. `research_federation_iam.limesurvey.build_admin_user` maps synthetic federated
   claims (`voperson_id`, `email`, `name`, entitlement) into a LimeSurvey
   admin-user identity record (`users_name=frieda-admin`,
   `full_name="Frieda Admin"`, `email=frieda-admin@example.org`, empty password).
2. That identity record is loaded into a running **LimeSurvey 6** via its native
   admin user import (`userManagement/importUsers`, `importUsers status=200`).
3. The admin user is verified in LimeSurvey's real `lime_users` table:
   `users_name` + `email` present, `full_name` matches the RFIC value.
4. Boundary invariants hold at runtime: the import record carries no
   survey-response fields and no password is generated or transported.

## Finding — RFIC CSV serializer vs LimeSurvey 6 import format

`render_admin_user_import_csv` emits the LimeSurvey-documented admin-user field
subset (`users_name;full_name;email;lang;password`). LimeSurvey 6's actual native
import expects its fuller export column layout
(`uid;users_name;password;full_name;parent_id;email;…;user_status;lang`,
discovered from LimeSurvey's own `exportUser`). The lab adapts the RFIC *identity
values* into that layout for the import; the runtime proves the **identity value
contract**, and records that aligning `render_admin_user_import_csv` with
LimeSurvey 6's real column set is a candidate helper enhancement (not a runtime
blocker — the identity mapping round-trips correctly).

Also noted: LimeSurvey RemoteControl is disabled by default, so verification
reads the database directly rather than via RC.

## Reproduce

```bash
cd labs/limesurvey-admin-identity
docker compose up -d
python3 smoke.py --json      # ok=true, proof_state=local_runtime_tested
docker compose down -v
```

Deterministic (no Docker): `python3 smoke.py --self-test --json`;
`python3 -m pytest tests/test_lab04_limesurvey.py -q`.

## Non-claims

- No production or institutional LimeSurvey, IdP, or federation was contacted.
- No survey-response data read, written, or processed; no participant flow.
- No RemoteControl mutation.
- The upstream MIT `AuthHelmholtzAAI` plugin is captured read-only and is NOT
  what this lab runs; the lab exercises the neutral RFIC Python identity helper.
