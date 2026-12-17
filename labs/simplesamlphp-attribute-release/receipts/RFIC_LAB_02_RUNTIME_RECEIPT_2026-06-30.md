# RFIC-LAB-02 Runtime Receipt — 2026-06-30

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
SCOPE: SimpleSAMLphp SAML attribute-release lab — proof record.

## Proof state

| Layer | State | Evidence |
|---|---|---|
| SAML attribute → RFIC claim bridge | `offline_helper_tested` (DEMONSTRATED) | `tests/test_saml_bridge.py` + `tests/test_lab02_simplesamlphp.py`, in the core `validate.sh` suite (210 passed) |
| Live SimpleSAMLphp IdP runtime SSO | `local_runtime_tested` (DEMONSTRATED) | `docker compose up -d`; `python3 smoke.py --json`; six personas returned `match=true`; teardown clean |

This receipt now claims `local_runtime_tested` for the local SimpleSAMLphp lab
only. The claim is narrow: a self-hosted, synthetic IdP released SAML attributes
to a synthetic in-script SP client, and the RFIC bridge parsed the released
assertions correctly. It does not claim production SAML readiness, federation
membership, Sirtfi / REFEDS certification, or validation against any real
institutional IdP or target service.

## What is proven (reproducible by anyone, no Docker)

The bridge maps SimpleSAMLphp-style attribute arrays (URI-NameFormat OIDs or
friendly names) into the RFIC claim contract and feeds the existing parser. All
six source-canon personas are proven deterministically:

| Persona | Proven behaviour |
|---|---|
| `alice-researcher` | identity parses; group `project/team` accepted |
| `bob-admin` | role entitlement preserved (`project_admin`), not collapsed to a group |
| `carol-no-entitlement` | identity parses; authorization valid-empty |
| `dave-missing-id` | no voPersonID → RFIC fails closed (`MissingRequiredClaim`) |
| `erin-resource` | `:res:` capability not misread as a group |
| `frank-unknown` | foreign-namespace group creates no trusted local group |

Reproduce:

```bash
bash validate.sh
python3 -m pytest tests/test_saml_bridge.py tests/test_lab02_simplesamlphp.py -q
python3 labs/simplesamlphp-attribute-release/smoke.py --self-test --json
```

## Runtime proof

```bash
cd labs/simplesamlphp-attribute-release
docker compose down -v
docker compose build --pull
docker compose up -d
python3 smoke.py --json
docker compose down -v
```

Runtime result:

- `ok=true`
- `proof_state=local_runtime_tested`
- `sp_role=synthetic in-script test client`
- six personas returned `match=true`
- raw attribute values were redacted from the smoke output
- teardown completed with `docker compose down -v`

Personas proven at runtime:

| Persona | Runtime result |
|---|---|
| `alice-researcher` | `voperson_id` present; group `project/team` accepted |
| `bob-admin` | role entitlement preserved as `project_admin` |
| `carol-no-entitlement` | identity parses; authorization valid-empty |
| `dave-missing-id` | missing `voperson_id` fails closed |
| `erin-resource` | `:res:` capability is not treated as a group |
| `frank-unknown` | foreign namespace creates no trusted local group |

## Compatibility fixes applied during runtime proof

Two committed lab fixes were required to make the SimpleSAMLphp `v2.5.2` runtime
match the official 2.x public-root behavior and metadata schema:

1. `baseurlpath` and smoke/health URLs use `/module.php/...` rather than the old
   `/simplesaml/module.php/...` prefix, because the container points Apache's
   `DocumentRoot` at `/var/simplesamlphp/public`.
2. The synthetic SP metadata represents `AssertionConsumerService` as an endpoint
   array with explicit HTTP-POST binding, rather than a bare string.

Both are now covered by `tests/test_lab02_simplesamlphp.py`.

## Non-claims

- No production or institutional IdP / SP / federation was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi / REFEDS R&S / CoCo certification.
- No production SAML readiness.
- No survey / ticket / course / license / notebook / lab / clinical / patient /
  specimen / result / report data was read or generated.
