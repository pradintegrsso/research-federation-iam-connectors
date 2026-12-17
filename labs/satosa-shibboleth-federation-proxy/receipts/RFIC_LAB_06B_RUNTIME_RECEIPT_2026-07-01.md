# RFIC-LAB-06b Runtime Receipt — 2026-07-01

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
CORRECTION (2026-12-17): `eduperson_scoped_affiliation` did not reach the OIDC claims in this lab, and the test did not check for it. Fixed in v0.8.0.
SCOPE: SATOSA federation-proxy (SAML→OIDC) lab, Shibboleth IdP 5.x upstream — proof record for 6b.

## Proof state

| Layer | State | Evidence |
|---|---|---|
| Shibboleth IdP config + conf overlay + custom JAAS module | `offline_helper_tested` (DEMONSTRATED) | `tests/test_lab06b_shibboleth.py`, in the core `validate.sh` suite (290 passed) |
| Live Shibboleth IdP → SATOSA SAML→OIDC runtime translation | `local_runtime_tested` (DEMONSTRATED) | `docker compose up -d --build`; `python3 smoke.py --json`; six personas returned `match=true`; reproduced twice from a clean `down -v`; teardown clean |

This receipt claims `local_runtime_tested` for the local Shibboleth-to-SATOSA
federation-proxy lab only. The claim is narrow: a self-hosted, synthetic
Shibboleth Identity Provider 5.2.3 (real, pinned official distribution)
released attributes through a real, pinned-digest SATOSA proxy (reused
unchanged from RFIC-LAB-06/6a except BASE hostname/port and the upstream
metadata target) to a synthetic in-script OIDC client, and the released OIDC
claims parsed correctly through the existing RFIC claim parser. It does not
claim production Shibboleth readiness, production proxy readiness, federation
membership, metadata registration, or Sirtfi / REFEDS certification.

## What is proven (reproducible by anyone, no Docker)

```bash
bash validate.sh
python3 -m pytest tests/test_lab06b_shibboleth.py -q
python3 labs/satosa-shibboleth-federation-proxy/smoke.py --self-test --json
```

## Runtime proof

```bash
cd labs/satosa-shibboleth-federation-proxy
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
- `upstream_idp=Shibboleth Identity Provider 5.x (real, pinned official distribution)`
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
| `dave-missing-id` | no `voperson_id` claim reaches the SP — SATOSA itself returns HTTP 500 with no OIDC redirect (same shape as 6a's own finding 3, see below), never a `code` |
| `erin-resource` | `:res:` capability survives but is not treated as a group |
| `frank-unknown` | foreign-namespace entitlement survives but creates no trusted local group |

## Mediation table (the proof surface)

Identical to 6a's own mediation table — this reuse-unchanged is itself part
of the 6b finding:

| SAML attribute as released | SATOSA internal name | OIDC claim |
|---|---|---|
| `voPersonID` (`urn:oid:1.3.6.1.4.1.25178.4.1.6`) | `voperson_id` | `voperson_id` |
| `eduPersonEntitlement` (`urn:oid:1.3.6.1.4.1.5923.1.1.1.7`) | `entitlement` | `eduperson_entitlement` |
| `eduPersonScopedAffiliation` (`urn:oid:1.3.6.1.4.1.5923.1.1.1.9`) | `affiliation` | `eduperson_scoped_affiliation` |
| `mail` (`urn:oid:0.9.2342.19200300.100.1.3`) | `mail` | `email` |
| `displayName` (`urn:oid:2.16.840.1.113730.3.1.241`) | `displayname` | `name` |

**The Shibboleth-side transcoding asymmetry is the exact mirror of SATOSA's
own pysaml2-side asymmetry from 6a.** Shibboleth's built-in attribute
transcoding registry (`conf/attributes/eduPerson.xml`,
`conf/attributes/inetOrgPerson.xml`, confirmed by extracting these real files
from `idp-conf-impl-5.2.3.jar`) already covers `eduPersonEntitlement`,
`eduPersonScopedAffiliation`, `mail`, and `displayName` with zero explicit
encoder configuration — but has no entry anywhere for `voPersonID` (confirmed
by grepping every shipped registry file for `voPerson`/`25178.4.1.6`; only
unrelated SCHAC attributes sharing the same Private Enterprise Number
matched), requiring the custom transcoding rule at
`conf/attributes/custom/rfic-lab06b-vopersonid.properties`. Four classic
eduPerson attributes handled by a bundled library default, one REFEDS/AARC
attribute needing an explicit custom rule — now empirically confirmed at
**both ends** of the SAML→OIDC translation stack, on two architecturally
different upstream IdP implementations.

## SATOSA reuse — the canon's Phase 6b prediction confirmed

The source canon's own Phase 6b seed predicted: "The SATOSA backend +
`internal_attributes.yaml` should need only metadata + attribute-name
adjustments, not a redesign — that reuse is itself a 6b finding." This is
exactly what happened: `satosa/` in this lab is a copy of 6a's own
`satosa/` directory with **only** `BASE` hostname/port and the upstream
metadata-fetch target changed. `internal_attributes.yaml`,
`attributemaps/zz_rfic_lab06b_vopersonid.py` (renamed but byte-for-byte
identical logic), `proxy_conf.yaml`'s `MICRO_SERVICES: []`, and both plugin
YAMLs are otherwise unchanged. SATOSA genuinely does not care which SAML IdP
implementation released the assertion, as long as the wire-format OIDs and
NameFormat match — which they do, because both IdPs emit URI NameFormat and
the same five OIDs.

## Empirical findings surfaced by this lab (the point of the exercise)

Full narrative in `README.md`. Summary of the six distinct, non-obvious
findings surfaced building this lab, none of which were predictable from
documentation alone:

1. **Shibboleth's metadata generator hardcodes a portless `https://` Location
   for every SAML2 endpoint**, independent of the literal scheme/port given in
   `idp.entityID` (confirmed by testing both an `http://...:8445` and an
   explicit `https://...:8445` entityID — both produced identical bare
   `https://idp-shib.localtest.me/idp/profile/...` Locations, no port). This
   forced the lab away from its original plain-HTTP plan (matching 6a's
   SimpleSAMLphp posture) toward a real self-signed HTTPS connector on the
   default port (443), specifically because the browser-mediated SSO redirect
   `smoke.py` follows is dialed by the client, not proxied internally.
2. **`SAML2.SSO`'s default relying-party profile attempts assertion
   encryption**, and fails with a SAML `Responder` status ("Failed to resolve
   an encryption key") for **every** persona (not just ones lacking
   attributes) when the relying party's metadata declares no encryption
   `KeyDescriptor` — which SATOSA's own generated SP metadata never does.
   Fixed via `p:encryptAssertions="false"` on `SAML2.SSO`, the exact override
   the shipped default `relying-party.xml`'s own header comment documents as
   the "common vendor scenario."
3. **`idp.storage.htmlLocalStorage=true` (the shipped default) inserts an
   intermediate JS-driven "Loading Session Information" auto-submit form**
   before the real login form — invisible to a real browser (which runs
   `doLoad()` automatically) but opaque to a headless script. `smoke.py`
   needed a generic "auto-submit through any non-credential intermediate form"
   loop, not just a single login-form-detection step.
4. **Two DIFFERENT, apparently-legacy XSD schema files
   (`shibboleth-attribute-resolver-{ad,dc}.xsd`) define types with the SAME
   short names ("Simple", "Script") as types ALREADY consolidated directly
   into the base `shibboleth-attribute-resolver.xsd`, in the single default
   namespace** — but the legacy versions have narrower content models (no
   `InputAttributeDefinition`/`InputDataConnector` support at all for
   "Script"). The base schema's own version, reached via the BARE
   (unqualified) type name with no extra `xsi:schemaLocation` entries needed,
   is `ScriptedDataConnector`, not `Script`. Attempting namespace-qualified
   `dc:Script` still fails, because the type itself lacks the dependency
   slot — the fix is using the correct bare type name, not qualification.
5. **The standalone `org.openjdk.nashorn:nashorn-core` engine (required
   because JDK 15+ dropped the JDK-bundled Nashorn) does not include the
   Rhino-compatibility globals** (`importClass`/`importPackage`/`Packages`)
   the old JDK-bundled Nashorn shipped. Java interop inside a
   `ScriptedDataConnector` script must use Nashorn's own native
   `Java.type("fully.qualified.Name")` syntax instead.
6. **`AttributeResolutionContext.getPrincipal()`** (confirmed by
   disassembling the class directly) returns the authenticated username as a
   plain `String`, directly bound as `resolutionContext` in every
   `ScriptedDataConnector`'s script context — no declared
   `InputAttributeDefinition` dependency on a separate `PrincipalName`
   AttributeDefinition is needed at all to key persona lookups on the
   logged-in username.

## Design decisions that avoided real deadlock/landmine risks

- **SATOSA→IdP trust (SATOSA fetching Shibboleth's metadata) is a live fetch
  over plain HTTP on the internal compose network**, reusing 6a's own
  established pattern unchanged (`RFIC_IDP_METADATA_URL` now points at
  Shibboleth's `/idp/shibboleth` endpoint instead of SimpleSAMLphp's).
- **IdP→SATOSA trust (Shibboleth trusting SATOSA's SP metadata) uses a
  `FilesystemMetadataProvider` with `failFastInitialization="false"`** so
  Jetty boots even though SATOSA's metadata file does not exist yet at
  container start (SATOSA always starts *after* this IdP, since SATOSA's own
  `depends_on: idp-shib: condition: service_healthy` is unchanged from 6a). A
  background loop in `entrypoint.sh` fetches SATOSA's metadata once reachable
  and `minRefreshDelay="PT5S"`/`maxRefreshDelay="PT15S"` bound how soon
  Shibboleth picks it up — no shared volume or reload-endpoint trigger
  needed.
- **The IdP is installed fresh at every container start** (`install.sh
  --noPrompt` into an ephemeral target directory) — signing, encryption,
  backchannel, and sealer keys are generated fresh every run and are never
  committed, matching the posture already established by every prior RFIC
  lab. Only the Jetty runtime (ee11 modules, webapp context descriptor, the
  self-signed keystore's *password*, which is a fixed synthetic constant) and
  this lab's own conf overlay + JAAS jar + Nashorn/ASM jars are baked into the
  image.
- **Jetty's own `plugin.sh`-based JettyBasePlugin and `nashorn` plugin
  installers could not be used non-interactively**: both require confirming a
  PGP-key-trust prompt even under `--noPrompt` ("Key import barred by user").
  This lab reproduces the JettyBasePlugin's own confirmed module set
  (extracted and read directly from its distribution tarball) against
  jetty-home directly, and fetches the Nashorn engine + its ASM runtime
  dependencies from Maven Central directly (all five jars sha256-pinned),
  bypassing the plugin installer entirely for both.

## Compatibility fixes applied during runtime proof

1. XML comments containing the literal string `--` (used as em-dash-style
   punctuation throughout this repo's Python/YAML comments) are illegal in
   real XML `<!-- -->` blocks and produced `SAXParseException`s at multiple
   points across `idp-context.xml`, `attribute-filter.xml`,
   `metadata-providers.xml`, `attribute-resolver.xml`,
   `authn/password-authn-config.xml`, and `relying-party.xml`. All rewritten
   to avoid the sequence (CDATA/JS-comment `--` usage is unaffected and left
   as-is).
2. `idp/entrypoint.sh`: added a fresh self-signed PKCS12 keystore generation
   step (`openssl req` + `openssl pkcs12 -export`) for Jetty's TLS connector
   (finding 1).
3. `idp/conf-overlay/relying-party.xml`: new file, `SAML2.SSO` instantiated
   with `p:encryptAssertions="false"` (finding 2).
4. `labs/satosa-shibboleth-federation-proxy/smoke.py`:
   `_advance_through_intermediate_forms()` added, auto-submitting any
   non-credential form encountered before the real login/SAMLResponse form
   (finding 3).
5. `idp/conf-overlay/attribute-resolver.xml`: `xsi:type="ScriptedDataConnector"`
   (not `Script`, qualified or otherwise); script uses
   `resolutionContext.getPrincipal()` instead of a declared `uid`
   `InputAttributeDefinition` dependency (findings 4 and 6).
6. `idp/conf-overlay/attribute-resolver.xml`: `Java.type(...)` instead of
   `importClass(Packages...)` for Java interop inside the script (finding 5).
7. `idp/Dockerfile` + `idp/entrypoint.sh`: Nashorn + ASM (asm, asm-commons,
   asm-tree, asm-util) jars fetched from Maven Central, sha256-pinned, staged
   into `edit-webapp/WEB-INF/lib` alongside the custom JAAS jar (finding 5's
   root cause — no scripting engine at all without this).

All seven are now covered by `tests/test_lab06b_shibboleth.py` (34 tests) and
`smoke.py --self-test` (34 checks).

## Non-claims

- No production or institutional IdP / SP / proxy was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi / REFEDS R&S / CoCo certification.
- No production Shibboleth readiness (no LDAP, no HTML Local Storage session
  hardening review, no consent flow, no production authentication backend,
  no production key/secret management) and no production proxy readiness; no
  replacement for a deployer's own metadata, privacy, or incident-response
  obligations.
- The downstream SP is a synthetic in-script OIDC client; a full second
  product SP is out of scope for 6b.
- No survey / ticket / course / license / notebook / lab / clinical / patient
  / specimen / result / report data was read or generated.
