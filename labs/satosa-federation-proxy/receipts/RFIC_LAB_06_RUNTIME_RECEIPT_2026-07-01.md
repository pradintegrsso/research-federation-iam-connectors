# RFIC-LAB-06 Runtime Receipt — 2026-07-01

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
SCOPE: SATOSA federation-proxy (SAML→OIDC) lab — proof record for 6a.

## Proof state

| Layer | State | Evidence |
|---|---|---|
| SATOSA config + custom attribute-converter map | `offline_helper_tested` (DEMONSTRATED) | `tests/test_lab06_satosa.py`, in the core `validate.sh` suite (256 passed) |
| Live SATOSA SAML→OIDC runtime translation | `local_runtime_tested` (DEMONSTRATED) | `docker compose up -d --build`; `python3 smoke.py --json`; six personas returned `match=true`; reproduced twice from a clean `down -v`; teardown clean |

This receipt claims `local_runtime_tested` for the local SATOSA
federation-proxy lab only. The claim is narrow: a self-hosted, synthetic SAML
IdP (reused unchanged from RFIC-LAB-02) released attributes through a real,
pinned-digest SATOSA proxy to a synthetic in-script OIDC client, and the
released OIDC claims parsed correctly through the existing RFIC claim parser.
It does not claim production proxy readiness, federation membership, metadata
registration, or Sirtfi / REFEDS certification.

## What is proven (reproducible by anyone, no Docker)

```bash
bash validate.sh
python3 -m pytest tests/test_lab06_satosa.py -q
python3 labs/satosa-federation-proxy/smoke.py --self-test --json
```

## Runtime proof

```bash
cd labs/satosa-federation-proxy
docker compose down -v
docker compose build --pull
docker compose up -d
python3 smoke.py --json
docker compose down -v
```

Runtime result (reproduced twice from a clean `down -v`, identical both
times):

- `ok=true`
- `proof_state=local_runtime_tested`
- `sp_role=synthetic in-script OIDC test client`
- grades: `proxy_up=true`, `saml_backend_wired=true`,
  `oidc_frontend_wired=true`, `local_runtime_tested=true`
- all six personas returned `match=true`
- raw attribute/claim values were redacted from the smoke output
- teardown completed with `docker compose down -v`

Personas proven at runtime:

| Persona | Runtime result |
|---|---|
| `alice-researcher` | `voperson_id` present as durable subject; group `project/team` accepted |
| `bob-admin` | role entitlement preserved as `project_admin` |
| `carol-no-entitlement` | identity survives; authorization valid-empty |
| `dave-missing-id` | no `voperson_id` claim reaches the SP — SATOSA itself returns HTTP 500 with no OIDC redirect (see finding 3 below), never a `code` |
| `erin-resource` | `:res:` capability survives but is not treated as a group |
| `frank-unknown` | foreign-namespace entitlement survives but creates no trusted local group |

## Mediation table (the proof surface)

| SAML attribute as released | Arrives in `ava` as | SATOSA internal name | OIDC claim |
|---|---|---|---|
| `urn:oid:1.3.6.1.4.1.25178.4.1.6` (voPersonID) | `voPersonID` (custom converter) | `voperson_id` | `voperson_id` |
| `urn:oid:1.3.6.1.4.1.5923.1.1.1.7` (eduPersonEntitlement) | `eduPersonEntitlement` (pysaml2 bundled) | `entitlement` | `eduperson_entitlement` |
| `urn:oid:1.3.6.1.4.1.5923.1.1.1.9` (eduPersonScopedAffiliation) | `eduPersonScopedAffiliation` (pysaml2 bundled) | `affiliation` | `eduperson_scoped_affiliation` |
| `urn:oid:0.9.2342.19200300.100.1.3` (mail) | `mail` (pysaml2 bundled) | `mail` | `email` |
| `urn:oid:2.16.840.1.113730.3.1.241` (displayName) | `displayName` (pysaml2 bundled) | `displayname` | `name` |

## Three empirical findings surfaced by this lab (the point of the exercise)

Full narrative in `README.md` "Attribute mediation table". Summary:

1. **pysaml2's bundled attribute-converter maps translate 4 of 5 attributes
   silently**, using a decade-old library default (`saml2/attributemaps/
   saml_uri.py`) an integrator reading only the wire-format assertion (raw
   OID `Name=`, no `FriendlyName=`) would never predict.
2. **voPersonID (REFEDS/AARC, newer than the bundled maps) needed two
   independent fixes, not one**: `allow_unknown_attributes` alone is
   insufficient because SATOSA's own `AttributeMapper` splits attribute names
   on `.` for nested-template support, and a raw OID URI is nothing but dots.
   The real fix is a custom pysaml2 attribute-converter map
   (`satosa/attributemaps/zz_rfic_lab06_vopersonid.py`) that must re-export
   the bundled `saml_uri.py` entries too, since only one converter survives
   per NameFormat identifier.
3. **`dave-missing-id`'s fail-closed is a proxy-level crash, not a clean OIDC
   denial.** SATOSA's `user_id_from_attrs` lookup is an unguarded dict access;
   a persona lacking the seed attribute produces an uncaught `KeyError` →
   HTTP 500 `SATOSAUnknownError`, with no `code`, no `error=`, no OIDC
   response reaching the SP at all. `smoke.py` grades this as fail-closed
   (the property under test still holds) while recording the harsher failure
   mode explicitly.

## Design decisions that avoided real deadlock/landmine risks

- **IdP→SATOSA trust is a static, certificate-free flatfile entry**, not a
  live `type: xml, url:` metadata fetch. A live fetch was tested and rejected:
  SimpleSAMLphp's XML metadata source is instantiated eagerly on every
  metadata-touching request, and an unreachable SATOSA at IdP boot throws a
  PHP `TypeError` (strict-typed `parseDescriptorsString(string $string)`
  fed `null`) out of the IdP's *own* metadata handler — breaking its
  healthcheck and deadlocking `depends_on: service_healthy`.
- **SATOSA→IdP trust is a one-time live fetch at container start** (the IdP's
  signing cert is regenerated every run, so it cannot be hardcoded), safe
  because compose's `depends_on: idp: condition: service_healthy` guarantees
  ordering.
- **The base SATOSA image declares `VOLUME /opt/satosa/etc`.** Config baked
  into the image via `COPY` is adopted into an anonymous volume the *first*
  time a container is created from that image tag; subsequent
  `--force-recreate` (without `-v`) silently reuses the stale volume. Every
  reproduce command in this receipt uses `down -v` first for this reason.

## Compatibility fixes applied during runtime proof

1. `docker-compose.yml`'s SATOSA healthcheck: a YAML folded block scalar
   (`>-`) introduced a leading space before `python3 -c "..."`'s first
   statement, producing a Python `IndentationError` on every healthcheck
   attempt. Fixed by writing the healthcheck as a single flow-scalar string.
2. `satosa/plugins/backends/saml2_backend.yaml`: `sp_config.
   allow_unknown_attributes: true` (superseded — see finding 2 above).
3. `satosa/internal_attributes.yaml`: `saml:` values corrected from raw OID
   URIs to pysaml2 friendly names for four attributes, and to the custom
   converter's `voPersonID` friendly name for the fifth (see finding 2).
4. `satosa/attributemaps/zz_rfic_lab06_vopersonid.py` + `entrypoint.sh` merge
   step: new custom attribute-converter map (finding 2).
5. `smoke.py`: `_run_persona` now catches `urllib.error.HTTPError` around the
   ACS POST and treats a SATOSA-level 5xx as a valid fail-closed signal
   (finding 3), instead of letting it crash the whole smoke run.

All five are now covered by `tests/test_lab06_satosa.py`.

## Non-claims

- No production or institutional IdP / SP / proxy was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi / REFEDS R&S / CoCo certification.
- No production proxy readiness; no replacement for a deployer's own
  metadata, privacy, or incident-response obligations.
- The downstream SP is a synthetic in-script OIDC client; a full second
  product SP is out of scope for 6a.
- No survey / ticket / course / license / notebook / lab / clinical / patient
  / specimen / result / report data was read or generated.
