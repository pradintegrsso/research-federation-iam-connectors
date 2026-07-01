# RFIC-LAB-06 — SATOSA Federation Proxy (SAML→OIDC claim survival)

Local-runtime lab proving that a synthetic persona's durable subject
(`voPersonID`) and AARC-G069 group entitlement survive translation through a
real **SATOSA** identity/service-provider proxy — SAML in, OIDC out — and
parse correctly into the RFIC claim contract on the downstream OIDC side.

This lab is **opt-in** and **firewalled from the deterministic core** (ROADMAP
Principle 6). `bash validate.sh` at the repo root never builds or runs this
lab; it only runs the offline self-test.

## Source anchors

Built from the RFIC-LAB-06 source canon
(`docs/RFIC_LAB_06_SATOSA_FEDERATION_PROXY_SOURCE_CANON.md`), which pins the
official SATOSA proxy documentation and config surfaces (SAT-01..06), reuses
RFIC-LAB-02's SimpleSAMLphp IdP (SSP-*) unchanged, and feeds the release into
the RFIC claim parser (RFIC-01) and the Helmholtz AAI attribute baseline
(RFIC-02).

## Why a proxy lab

Every prior RFIC runtime lab tested the claim contract at a single endpoint
(OIDC in LAB-01/03, SAML in LAB-02, admin-import in LAB-04, proxy-header in
LAB-05). The AARC Blueprint Architecture that research federations actually run
places an IdP/SP **proxy** between upstream IdPs and downstream SPs, and that
proxy is exactly where durable subjects and entitlements are dropped, renamed,
or mangled. LAB-06 drives a real SAML→OIDC translation and records **where**
attribute mediation happens.

## Topology

```
synthetic OIDC SP (in-script test client, smoke.py)
        │  OIDC authorization-code (HTTPS)
        ▼
SATOSA  ── OIDC frontend (OP)  ──┐
        └─ SAML2 backend (SP)  ──┘  internal_attributes.yaml mediates
        │  SAML2 SP-initiated SSO (HTTP)
        ▼
SimpleSAMLphp IdP  (reused from RFIC-LAB-02, unchanged, synthetic personas)
```

| Component | Where | Hostname |
|---|---|---|
| SimpleSAMLphp IdP (RFIC-LAB-02, reused unchanged) | `../simplesamlphp-attribute-release/idp` build context | `idp.localtest.me:8081` → 127.0.0.1 |
| SATOSA proxy | `satosa/` Docker build, pinned `satosa/satosa` image digest | `satosa.localtest.me:8443` → 127.0.0.1 |
| Downstream OIDC SP | synthetic in-script test client in `smoke.py` | n/a — consumes the released tokens/claims directly |

`*.localtest.me` resolves to `127.0.0.1` with no `/etc/hosts` edit. SATOSA
serves HTTPS with a self-signed certificate generated fresh at container start
(never committed) — `BASE` in `proxy_conf.yaml` must be `https://` for
SATOSA's own metadata generation and OIDC provider config to be internally
consistent.

### LAB-02 is reused, not modified

`idp-overlay/` adds exactly one thing beyond RFIC-LAB-02's own IdP: a second,
LAB-06-owned flatfile SAML metadata source
(`idp-overlay/metadata-lab06/saml20-sp-remote.php`) trusting SATOSA's SAML2
backend as an SP. LAB-02's own `idp/` files
(`authsources.php`, `saml20-idp-hosted.php`, `saml20-sp-remote.php`,
`Dockerfile`) are never touched.

The added trust entry is **fully static and certificate-free** — no
AuthnRequest signature validation, no assertion encryption — matching the
trust posture LAB-02 already uses for its own synthetic SP. A live metadata
fetch from the IdP side (`type: xml, url: https://satosa:.../...`) was
considered and rejected: SimpleSAMLphp's XML metadata source is instantiated
eagerly on **every** request that touches metadata resolution, and an
unreachable SATOSA at IdP boot would throw a PHP `TypeError` out of the IdP's
own metadata handler — breaking the IdP's own healthcheck and deadlocking
`docker compose`'s `depends_on: service_healthy` ordering. The static entry
has no such dependency in either direction; see `idp-overlay/config.php` for
the full reasoning.

The other metadata direction — SATOSA trusting the IdP — **does** need a live
fetch, because the IdP's SAML signing certificate is regenerated every
container start (LAB-02's own `idp/entrypoint.sh`). `satosa/entrypoint.sh`
fetches `http://idp:8080/module.php/saml/idp/metadata` once, over the internal
compose network, before SATOSA's own metadata generation runs — safe, because
`depends_on: idp: condition: service_healthy` guarantees the IdP is already up.

## Synthetic personas (reused from RFIC-LAB-02, unchanged)

| Persona | Expected outcome after SAML→OIDC translation |
|---|---|
| `alice-researcher` | `voperson_id` survives as durable subject; `project:team` entitlement → `project/team` group downstream |
| `bob-admin` | role entitlement preserved (`project_admin`), not collapsed |
| `carol-no-entitlement` | identity survives; authorization valid-empty |
| `dave-missing-id` | no `voPersonID` released → no durable subject downstream → RFIC fails closed (SATOSA itself never issues a code — see below) |
| `erin-resource` | `:res:` capability survives but is not a group downstream |
| `frank-unknown` | foreign-namespace entitlement survives but creates no trusted local group downstream |

## Attribute mediation table

`satosa/internal_attributes.yaml` is the proof surface (SAT-03) — and the
central empirical finding of this lab. Confirmed by feeding a real captured
assertion straight into `SAMLBackend.sp.parse_authn_request_response()` inside
the pinned image and printing the resulting `ava` dict AND the mapped internal
attributes (source reading alone was misleading here — see note below):
pysaml2's bundled attribute-converter maps load by default (there is no "no
translation" mode), and the one map whose `identifier` matches our IdP's
NameFormat (`urn:oasis:names:tc:SAML:2.0:attrname-format:uri`) — `saml_uri.py`
— **does** cover the classic eduPerson / UCL-dir-pilot / Netscape-LDAP OIDs.
Four of our five attributes arrive already translated to a friendly name.
**voPersonID does not** — it is a REFEDS/AARC schema attribute published years
after pysaml2's classic bundled maps, so it has no entry anywhere:

| SAML attribute as released | Arrives in SATOSA's `ava` as | SATOSA internal name | OIDC claim |
|---|---|---|---|
| `urn:oid:1.3.6.1.4.1.25178.4.1.6` (voPersonID) | `voPersonID` (custom converter, see below) | `voperson_id` | `voperson_id` |
| `urn:oid:1.3.6.1.4.1.5923.1.1.1.7` (eduPersonEntitlement) | `eduPersonEntitlement` (pysaml2-translated) | `entitlement` | `eduperson_entitlement` |
| `urn:oid:1.3.6.1.4.1.5923.1.1.1.9` (eduPersonScopedAffiliation) | `eduPersonScopedAffiliation` (pysaml2-translated) | `affiliation` | `eduperson_scoped_affiliation` |
| `urn:oid:0.9.2342.19200300.100.1.3` (mail) | `mail` (pysaml2-translated) | `mail` | `email` |
| `urn:oid:2.16.840.1.113730.3.1.241` (displayName) | `displayName` (pysaml2-translated) | `displayname` | `name` |

This asymmetry is exactly the deployment-relevant fact a proxy hides: an
integrator reading only the wire format (raw OID Names, no `FriendlyName=`
attribute anywhere in the assertion XML) would reasonably map every attribute
by its OID — and get four of five silently wrong, because the *proxy's own
bundled library* renames them in flight before the operator's own mapping file
ever runs.

**voPersonID needed two more fixes, not one.** First finding:
`sp_config.allow_unknown_attributes: true` lets an unmapped attribute survive
into `ava` under its raw OID name instead of being silently dropped — but that
alone was not enough. Second, independent finding: SATOSA's own
`AttributeMapper._get_nested_attribute_value()` splits the
internal_attributes.yaml `saml:` name on `.` (for nested-attribute-template
support), and a raw OID URI is nothing but dots, so the lookup fails a second
time in a completely different layer even once the attribute survives into
`ava`. The actual fix — `satosa/attributemaps/zz_rfic_lab06_vopersonid.py`, a
custom pysaml2 attribute-converter map loaded via `attribute_map_dir:
attributemaps` — gives voPersonID a dot-free friendly name (`voPersonID`)
exactly like the other four attributes already have, which is what a real
SATOSA deployment would do for any attribute pysaml2 doesn't ship a map for.
`allow_unknown_attributes` turned out to be unnecessary once the custom map is
in place and was removed.

**A third, harsher finding, discovered via `dave-missing-id`:** SATOSA's core
`user_id_from_attrs` lookup (`satosa/base.py _auth_resp_callback_func`) is an
*unguarded* dict access —
`internal_response.attributes[attr]` for each attribute named in
`user_id_from_attrs`. For a persona with no `voperson_id` key at all (Dave,
correctly, per design implication #8), this raises an uncaught `KeyError`,
caught only by SATOSA's generic WSGI exception handler and turned into an
HTTP 500 `SATOSAUnknownError` — **not** a graceful OIDC `error=access_denied`
redirect. No `code`, no `error` query param, nothing reaches the downstream SP
at all. This is a stronger, uglier fail-closed than a clean protocol-level
denial, but the property under test — no durable subject, no tokens, ever —
still holds. `smoke.py` treats this 5xx as a valid fail-closed signal for
Dave and records it explicitly (`satosa_proxy_level_error_status`).

`voperson_id` also seeds SATOSA's internal `user_id_from_attrs`, which feeds
the OIDC frontend's hashed, pairwise `sub` — orthogonal to the claim-survival
proof (see guardrail below).

## Operator guardrails (non-negotiable, 2026-07-01)

1. **`sub` is never asserted as the durable subject.** This SATOSA version's
   OIDC frontend has no `sub_mirror_subject` option at all (confirmed by
   reading `satosa.frontends.openid_connect.OpenIDConnectFrontend` in the
   pinned image) — every subject is a `HashBasedSubjectIdentifierFactory`
   pairwise hash, unconditionally. The durable-subject proof is: `voperson_id`
   survives as an OIDC claim, and `normalize_claims(..., required_subject_claims=("voperson_id",))`
   returns it as `subject_key` — never falling back to `sub`.
2. **6a is straight-through.** `MICRO_SERVICES: []` — no entitlement
   rewriting, 1:1 attribute map only.

## Run it

Deterministic (no Docker — part of `validate.sh`):

```bash
python3 labs/satosa-federation-proxy/smoke.py --self-test --json
python3 -m pytest tests/test_lab06_satosa.py -q
```

Runtime (Docker), from the lab directory:

```bash
cd labs/satosa-federation-proxy
docker compose up -d --build
python3 smoke.py --json
docker compose down -v
```

The runtime smoke moves the proof state to `local_runtime_tested` only if
every persona check passes. Grades: `proxy_up` → `saml_backend_wired` →
`oidc_frontend_wired` → `local_runtime_tested`. The exact reproduce commands
and the persona-by-persona result are recorded in the lab receipt.

## Non-claims

- No production, institutional, or federation IdP/SP/proxy was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi, REFEDS R&S, or REFEDS CoCo certification is claimed.
- No production proxy readiness; no replacement for a deployer's own
  metadata, privacy, or incident-response obligations.
- The downstream SP is a synthetic in-script OIDC client; a full second
  product SP is out of scope for 6a.
- No survey, ticket, course, license, notebook, lab, clinical, patient,
  specimen, result, or report data is read or generated.

## Teardown

`docker compose down -v` removes both containers and their volumes. All
signing material (`https.key/crt`, `backend.key/crt`, `frontend.key`,
`metadata.key/crt`) is generated inside the SATOSA container only, at every
container start, and is never written back to the repo.

## Phase 6b

After 6a proves `local_runtime_tested`, 6b replaces (or adds alongside) the
SimpleSAMLphp IdP with a real Shibboleth IdP upstream for heavier academic-SAML
realism (attribute-resolver, attribute-filter, persistent NameID). See the
source canon's Phase 6b seed.

**Done (2026-07-01)**: `labs/satosa-shibboleth-federation-proxy/` —
`local_runtime_tested`, all six personas reproduced twice from a clean
`down -v`. This SATOSA config was reused with only BASE hostname/port and the
upstream metadata target changed, confirming the canon's own prediction that
6b would need no SATOSA redesign. Receipt:
`../satosa-shibboleth-federation-proxy/receipts/RFIC_LAB_06B_RUNTIME_RECEIPT_2026-07-01.md`.
