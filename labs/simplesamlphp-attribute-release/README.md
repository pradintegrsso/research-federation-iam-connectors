# RFIC-LAB-02 — SimpleSAMLphp Attribute-Release Lab

Local-runtime lab proving SAML attribute release from a SimpleSAMLphp Identity
Provider into the RFIC claim contract, with synthetic users only.

This lab is **opt-in** and **firewalled from the deterministic core** (ROADMAP
Principle 6). `bash validate.sh` at the repo root never builds or runs this lab;
it only runs the offline self-test and the deterministic SAML-bridge tests.

## Source anchors

Built from the RFIC-LAB-02 source canon
(`docs/RFIC_LAB_02_SIMPLESAMLPHP_ATTRIBUTE_RELEASE_SOURCE_CANON.md`), which pins
the official SimpleSAMLphp installation (SSP-01), IdP (SSP-02..06), and SP
(SSP-07..11) documentation surfaces, plus the RFIC claim parser (RFIC-01) and the
Helmholtz AAI attribute baseline (RFIC-02).

## Topology

| Component | Where | Hostname |
|---|---|---|
| SimpleSAMLphp IdP (pinned upstream `v2.5.6`) | `idp/` Docker build | `idp.localtest.me:8081` → 127.0.0.1 |
| Service Provider | synthetic in-script test client in `smoke.py` | n/a (consumes the released assertion directly) |

The IdP and the SP role use **distinct hostnames** as the IdP guide requires
(SSP design implication: a co-located IdP and SP must not share a hostname).
`*.localtest.me` resolves to `127.0.0.1` with no `/etc/hosts` edit.

The SP role is performed by the smoke client rather than a second SimpleSAMLphp
SP instance. This keeps the lab single-container and fully inspectable: the smoke
client drives a real IdP-initiated SSO, captures the **actual** signed assertion
the IdP releases, and bridges its attributes through the RFIC parser. A full
second SimpleSAMLphp SP (canon EP-03) is a candidate deepening, recorded as a
non-claim below.

## Synthetic personas

All identifiers are fictional `example.org` values (`idp/config/authsources.php`).
Attributes use SAML 2 URI NameFormat OIDs (SSP-05).

| Persona | Released | Expected RFIC outcome |
|---|---|---|
| `alice-researcher` | voPersonID + mail + displayName + affiliation + group entitlement | identity parses; group `project/team` accepted |
| `bob-admin` | voPersonID + role entitlement | role preserved (`project_admin`), not collapsed to a group |
| `carol-no-entitlement` | identity + affiliation, no entitlement | identity parses; authorization valid-empty |
| `dave-missing-id` | profile + entitlement, **no voPersonID** | RFIC fails closed for durable identity |
| `erin-resource` | voPersonID + `:res:` capability | resource capability not misread as a group |
| `frank-unknown` | voPersonID + foreign-namespace group | unknown namespace creates no trusted local group |

## Run it

Deterministic (no Docker — part of `validate.sh`):

```bash
python3 labs/simplesamlphp-attribute-release/smoke.py --self-test --json
python3 -m pytest tests/test_saml_bridge.py tests/test_lab02_simplesamlphp.py -q
```

Runtime (Docker), from the lab directory:

```bash
cd labs/simplesamlphp-attribute-release
docker compose up -d --build --wait
python3 smoke.py --json
docker compose down -v
```

The runtime smoke moves the common claim layer to `local_runtime_tested` for
SAML-shaped attribute release **only if every persona check passes**. The exact
reproduce commands are recorded in the lab receipt.

## Non-claims

- No production or institutional IdP, SP, or federation was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi, REFEDS R&S, or REFEDS CoCo certification is claimed.
- No production SAML readiness.
- The Service Provider is a synthetic test client; a full SimpleSAMLphp SP
  (EP-03) is a candidate deepening, not a current claim.
- No survey, ticket, course, license, notebook, lab, clinical, patient,
  specimen, result, or report data is read or generated.

## Teardown

`docker compose down -v` removes the container and its volumes. Signing material
is generated inside the container only and is never written back to the repo.
