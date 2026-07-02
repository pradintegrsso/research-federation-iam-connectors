# SATOSA + Shibboleth Federation Attribute-Mediation Troubleshooting

Status: `TROUBLESHOOTING_GUIDE` — symptom → cause → fix reference derived from the
RFIC-LAB-06 (SATOSA + SimpleSAMLphp) and RFIC-LAB-06b (SATOSA + Shibboleth IdP)
local-runtime federation-proxy labs. Proof state of the underlying labs:
`local_runtime_tested`, which is explicitly distinct from production validation.

This guide collects the attribute-mediation and IdP-config issues that surfaced
while running a **SATOSA** SAML→OIDC proxy in front of two different synthetic
SAML Identity Providers and translating their released attributes into OIDC
claims. Every finding was observed against a self-hosted, containerized,
synthetic stack — real code paths, pinned-digest images, synthetic personas. It
is a troubleshooting reference, not a deployment manual: see
[section 15](#15-not-production-guidance) for the full non-claims boundary before
applying any of it to a real deployment.

This repository is an **unofficial, offline helper layer** (see
[`../DISCLAIMER.md`](../DISCLAIMER.md)). It does not run an Identity Provider, a
Service Provider, or a production proxy.

---

## 1. Orientation — SATOSA's two directions

SATOSA is a translating proxy. Attributes flow through it in one direction, but
the two ends speak different protocols and are configured separately:

```
upstream SAML IdP
      │  SAML2 SP-initiated SSO
      ▼
SATOSA  ─ SAML2 backend  (SATOSA is an SP toward the IdP)
        ─ internal attribute model   ← internal_attributes.yaml mediates here
        ─ OIDC frontend  (SATOSA is an OP toward the downstream client)
      │  OIDC authorization-code
      ▼
downstream OIDC client / SP
```

Two facts to hold before touching any config:

- **Trust is asymmetric and configured in two independent places.**
  SATOSA-trusts-the-IdP (the backend/SP metadata SATOSA consumes) and
  the-IdP-trusts-SATOSA (the IdP's own view of SATOSA-as-SP) are separate
  configurations that can fail independently. Most "it worked yesterday" boot
  failures are one direction of metadata trust, not both.
- **SATOSA never keys off the raw SAML wire-format OID.** The incoming assertion
  is run through a translation layer (pysaml2's bundled attribute-converter maps)
  **before** any operator mapping file is consulted. This is the root of most
  attribute-mediation confusion — see [section 2](#2-why-internal_attributesyaml-is-the-load-bearing-mediation-surface).

One more early fact so you don't chase it later: SATOSA's OIDC frontend emits a
**pairwise-hashed `sub`** per relying party by design. The durable identifier is
carried on a *separate* claim (`voperson_id`), never on `sub` — see
[section 11](#11-a-missing-durable-subject-fails-closed-as-an-http-500-not-a-clean-oidc-denial).

Finally: RFIC-LAB-06b reused LAB-06's SATOSA configuration almost verbatim (only
the `BASE` hostname/port and the upstream metadata target changed), so every
SATOSA-layer finding in this guide applies whether the upstream IdP is
SimpleSAMLphp or Shibboleth. The Shibboleth-specific findings
([sections 5–10](#5-shibboleth-hardcodes-a-portless-https-metadata-endpoint-location-tls-is-forced))
are the IdP end only.

---

## 2. Why `internal_attributes.yaml` is the load-bearing mediation surface

`internal_attributes.yaml` is the **second of two** mediation layers, and it only
works because it is keyed to the *output* of a hidden first layer. This is the
single most important conceptual correction in this guide.

**Symptom.** You read the raw SAML assertion XML, see `Name="urn:oid:..."` (with
no `FriendlyName=` anywhere), write your `internal_attributes.yaml` `saml:` keys
using those raw OID URIs — and 4 of 5 attributes silently never reach the OIDC
claim.

**Cause.** SATOSA/pysaml2 **always** applies its bundled attribute-converter maps
first. The bundled map whose `identifier` matches the assertion's NameFormat
(`urn:oasis:names:tc:SAML:2.0:attrname-format:uri` → `saml_uri.py`, a long-standing
library default covering classic eduPerson / dir-pilot / Netscape-LDAP OIDs)
renames each attribute to a friendly name *in flight*. There is no "no-translation"
mode. Your `internal_attributes.yaml` `saml:` key is matched against **that
friendly name**, not against the wire OID.

**Fix.** Reference the pysaml2 **friendly name** in the `saml:` value — not the raw
OID. And confirm the actual translated name empirically rather than inferring it
from the wire XML: feed a captured assertion into
`SAMLBackend.sp.parse_authn_request_response()` inside your pinned image and print
the resulting `ava` dict. (Reading source alone was misleading here.)

The committed mediation block, reproducible byte-for-byte (identical across both
labs except its header comment):

```yaml
attributes:
  voperson_id:
    saml: ["voPersonID"]
    openid: [voperson_id]
  entitlement:
    saml: ["eduPersonEntitlement"]
    openid: [eduperson_entitlement]
  affiliation:
    saml: ["eduPersonScopedAffiliation"]
    openid: [eduperson_scoped_affiliation]
  mail:
    saml: ["mail"]
    openid: [email]
  displayname:
    saml: ["displayName"]
    openid: [name]
user_id_from_attrs: [voperson_id]
user_id_to_attr: voperson_id
```

The four classic attributes need **zero** custom work — their friendly names come
from the bundled converter. Only `voPersonID` needs a custom converter
([section 4](#4-vopersonid-needs-a-custom-pysaml2-converter--and-it-is-a-two-fix-problem)).

---

## 3. The mediation table (primary reference)

Trace any attribute end to end. `Converter` shows which layer assigns the friendly
name the `internal_attributes.yaml` `saml:` key must match:

| SAML attribute as released | Arrives in SATOSA `ava` as | Converter | internal name | OIDC claim |
|---|---|---|---|---|
| `urn:oid:1.3.6.1.4.1.25178.4.1.6` (voPersonID) | `voPersonID` | **CUSTOM** (`zz_rfic_lab06_vopersonid.py`) | `voperson_id` | `voperson_id` |
| `urn:oid:1.3.6.1.4.1.5923.1.1.1.7` (eduPersonEntitlement) | `eduPersonEntitlement` | BUNDLED (pysaml2 `saml_uri.py`) | `entitlement` | `eduperson_entitlement` |
| `urn:oid:1.3.6.1.4.1.5923.1.1.1.9` (eduPersonScopedAffiliation) | `eduPersonScopedAffiliation` | BUNDLED (pysaml2 `saml_uri.py`) | `affiliation` | `eduperson_scoped_affiliation` |
| `urn:oid:0.9.2342.19200300.100.1.3` (mail) | `mail` | BUNDLED (pysaml2 `saml_uri.py`) | `mail` | `email` |
| `urn:oid:2.16.840.1.113730.3.1.241` (displayName) | `displayName` | BUNDLED (pysaml2 `saml_uri.py`) | `displayname` | `name` |

The one asymmetry: `voPersonID` is the only row on a **custom** converter; the
other four use the pysaml2 **bundled** converter. That asymmetry is
[section 4](#4-vopersonid-needs-a-custom-pysaml2-converter--and-it-is-a-two-fix-problem),
and it recurs on the IdP side too ([section 12](#12-attribute-registry-asymmetry-confirmed-at-both-ends-the-cross-lab-lesson)).

This table is identical whether the upstream is SimpleSAMLphp (LAB-06) or
Shibboleth (LAB-06b): SATOSA does not care which IdP software released the
assertion, as long as the OIDs and the URI NameFormat match. When you write your
own `internal_attributes.yaml`, trace the friendly name pysaml2 actually assigns
(print `ava`), not the raw wire OID.

---

## 4. voPersonID needs a CUSTOM pysaml2 converter — and it is a two-fix problem

**Symptom.** `voPersonID` (`urn:oid:1.3.6.1.4.1.25178.4.1.6`) never reaches the
OIDC claim even though the other four attributes work. It is a REFEDS/AARC-schema
attribute published years after pysaml2's classic bundled maps, so it has **no
entry in any bundled converter** and is silently dropped from `ava`.

**First attempt (insufficient).** Setting `sp_config.allow_unknown_attributes: true`
in the SAML2 backend plugin YAML lets an unmapped attribute survive into `ava`
under its raw OID name instead of being dropped — but it does **not** make
`voPersonID` reach the claim.

**Why the first fix is not enough (the second failure layer).** SATOSA's own
`AttributeMapper` splits the `internal_attributes.yaml` `saml:` name on `.` (for
nested-attribute-template support). A raw OID URI is nothing but dots, so the
lookup fails a *second* time, in a completely different layer, even after the
attribute survives into `ava`.

**Correct fix.** Author a custom pysaml2 attribute-converter map (e.g.
`satosa/attributemaps/zz_rfic_lab06_vopersonid.py`, loaded via `proxy_conf.yaml`
`attribute_map_dir: attributemaps`) that gives `voPersonID` a **dot-free friendly
name** (`voPersonID`) exactly like the other four already have. This closes both
layers at once: the attribute survives into `ava` under a friendly name, and the
dot-free name survives the internal dot-split lookup.

**Critical sub-rule — do not silently break the four working attributes.** Only
**one** converter survives per NameFormat identifier (last-loaded-wins in the
sorted converter load order). Your custom map for that NameFormat must therefore
**re-export every entry from the bundled `saml_uri.py`**; a custom map that does
*not* re-export the bundled entries silently breaks `mail` / `displayName` /
`eduPersonEntitlement` / `eduPersonScopedAffiliation`. The `zz_` filename prefix is
deliberate: it sorts last so the re-exporting map is the one that wins.

**Cleanup.** Once the custom converter is in place, `allow_unknown_attributes`
becomes unnecessary and was removed. Don't leave both in as if both were required.

**Verification.** Confirmed empirically by feeding a real captured assertion into
`SAMLBackend.sp.parse_authn_request_response()` inside the pinned image and printing
`ava` plus the mapped internal attributes — reading source alone was misleading.

---

## 5. Shibboleth hardcodes a portless `https://` metadata endpoint Location (TLS is forced)

**Symptom.** You set an `http://...:8445` (or even an explicit `https://...:8445`)
`idp.entityID`, expecting plain-HTTP or custom-port SSO endpoints — but the
generated `/idp/shibboleth` metadata writes every SAML2 endpoint `Location` as a
bare `https://<idp.host.name>/idp/profile/...` with **no port at all**. The
browser-mediated SSO redirect then dials the scheme default (443), so plain HTTP
cannot work.

**Cause.** Shibboleth's own metadata generator assumes a production-shaped HTTPS
deployment. It does not treat `http://` in the entityID as a hint; it always
applies the SAML implicit-port convention regardless of the configured entityID
scheme/port. Confirmed empirically: both an `http://` and an explicit `https://`
entityID produced the *identical* portless `https://` Location.

**Fix.** Run Shibboleth on a real HTTPS connector on default port 443, with a
fresh self-signed PKCS12 keystore generated at every container start (`openssl req`
+ `openssl pkcs12 -export` in the entrypoint; a Jetty TLS-connector overlay). Keep
a **separate internal-only plain-HTTP connector** (port 8080) used *only* for the
proxy's server-to-server metadata fetch over the internal network. Do not attempt
browser-facing SSO endpoints over plain HTTP regardless of entityID scheme.

**Contrast.** SimpleSAMLphp (LAB-06) and SATOSA are far more relaxed about
scheme/port than Shibboleth's tooling — this rigidity is Shibboleth-specific.

---

## 6. Shibboleth fails "Failed to resolve an encryption key" for every persona

**Symptom.** **Every** login attempt — every persona, not just ones missing
attributes — fails with a SAML `Responder` status, exact message *"Failed to
resolve an encryption key."* No persona ever completes SSO.

**Cause.** Shibboleth's default `SAML2.SSO` relying-party profile attempts to
**encrypt the assertion**. The relying party here (SATOSA, acting as the SP) does
not publish an encryption `KeyDescriptor` in its generated SP metadata — SATOSA's
generated SP metadata never does. With no key to encrypt against, Shibboleth fails
closed on *every* response. Because this is a profile-level
encryption-key-resolution failure and not an attribute-release failure, it hits
all personas uniformly.

**Fix.** Add a `relying-party.xml` conf overlay with the `SAML2.SSO` bean
instantiated as `p:encryptAssertions="false"`. This is exactly the override that
Shibboleth's own shipped default `relying-party.xml` header comment documents as
the "common vendor scenario" for SPs that don't publish an encryption key.

**Why the synthetic SP needed no encryption.** The downstream SP in these labs is
a synthetic in-script OIDC test client, and SATOSA's SP metadata carries no
encryption `KeyDescriptor`; disabling assertion encryption at the profile level is
the correct match for an SP with no published encryption key. Note that all key
material here is ephemeral-by-design (see
[section 15](#keys-are-ephemeral-by-design)) — this is not a key-management
reference.

---

## 7. `htmlLocalStorage` inserts a JS auto-submit intermediate form (headless clients stall)

**Symptom.** A headless HTTP client driving Shibboleth login reaches an opaque
intermediate HTML page ("Loading Session Information") with no visible login fields
and no obvious next step, and cannot proceed. A real browser sails through it
invisibly.

**Cause.** With the shipped default `idp.storage.htmlLocalStorage=true`, Shibboleth
inserts a client-side-JavaScript (`doLoad()`) auto-submit page before the real
login form, as a storage-probe / session bootstrap. It is invisible by design to
anything that does not execute JavaScript.

**Fix (client-side, not an IdP change).** A headless client must generically
auto-submit **any** intermediate, non-credential HTML form it encounters before
reaching the real login / `SAMLResponse` form — do not assume the first form after
the SSO redirect is the login form. In the lab this is `smoke.py`'s
`_advance_through_intermediate_forms()` loop.

This is a client-side scripting concern for anyone automating Shibboleth login,
**not** a production security issue and not something to "fix" by disabling storage
on the IdP side.

---

## 8. Schema trap: use `ScriptedDataConnector`, not `Script` (qualified or not)

**Symptom.** A scripted `DataConnector` that needs to declare
`InputAttributeDefinition` / `InputDataConnector` dependencies fails schema
validation when typed as `Script`; switching to the namespace-qualified
`dc:Script` still fails.

**Cause.** Legacy XSD files (`shibboleth-attribute-resolver-ad.xsd` /
`-dc.xsd`) define types with the **same short names** ("Simple", "Script") as types
already consolidated into the base `shibboleth-attribute-resolver.xsd` default
namespace — but the legacy `Script` type has a **narrower content model** with no
support for `InputAttributeDefinition` / `InputDataConnector` at all.
Namespace-qualifying `dc:Script` does not help, because that legacy type is
structurally narrower, not merely differently-named.

**Fix.** Use the bare type name `xsi:type="ScriptedDataConnector"`, which resolves
to the modern consolidated base-schema type with the full content model. Do **not**
use `Script`, and do **not** use a namespace-qualified `dc:Script`.

Takeaway: when a `DataConnector` needs script-declared dependencies, the correct
bare type is `ScriptedDataConnector`; the legacy `Script` type cannot support those
dependencies regardless of qualification.

---

## 9. Standalone Nashorn: use `Java.type(...)`, not `importClass` / `Packages`

**Symptom.** A `ScriptedDataConnector` script that uses `importClass`,
`importPackage`, or `Packages` for Java interop fails on a modern JDK (15+)
Shibboleth build.

**Cause.** JDK 15+ removed the JDK-bundled Nashorn engine, so the build depends on
the **standalone** `org.openjdk.nashorn:nashorn-core` engine. That standalone
distribution intentionally does **not** carry forward the legacy
Rhino-compatibility globals (`importClass` / `importPackage` / `Packages`).

**Fix (script side).** Use Nashorn's native `Java.type("fully.qualified.ClassName")`
syntax for Java interop.

**Fix (build side).** The standalone Nashorn engine **plus its ASM runtime
dependency jars** (`asm`, `asm-commons`, `asm-tree`, `asm-util`) must be explicitly
fetched (sha256-pinned) and staged into the webapp `WEB-INF/lib` — without these
jars there is no scripting engine at all.

Adjacent build gotcha: Shibboleth's JettyBasePlugin and the nashorn-plugin
installers cannot run non-interactively — both block on a PGP-key-trust
confirmation even under `--noPrompt` ("Key import barred by user"). The lab
bypasses the installers entirely: it extracts the plugin's own shipped module set
from its distribution tarball and applies it directly against `jetty-home`, and
fetches the scripting jars directly with hash pinning.

---

## 10. `resolutionContext.getPrincipal()` — no `InputAttributeDefinition` dependency needed

**Assumption to correct.** Integrators often assume they must declare an
`InputAttributeDefinition` dependency on a `uid` / `PrincipalName` attribute to key
a `ScriptedDataConnector`'s per-user logic on the logged-in username.

**Finding.** `AttributeResolutionContext.getPrincipal()` returns the authenticated
username directly as a plain `String`, and `resolutionContext` is already bound in
every `ScriptedDataConnector`'s script context. No separate declared
`InputAttributeDefinition` dependency is required. (Confirmed by disassembling the
class directly.)

**Simplification.** Call `resolutionContext.getPrincipal()` directly to key
per-user logic (e.g. a per-persona attribute-table lookup) instead of declaring an
extra input dependency. This removes an otherwise-assumed-necessary dependency
declaration — a config simplification, not a bug fix.

---

## 11. A missing durable subject fails closed as an HTTP 500 (not a clean OIDC denial)

**Symptom.** A persona that releases no `voPersonID` (by design) does **not** get a
clean OIDC `error=access_denied` redirect. The downstream SP receives **no OIDC
response at all**, and SATOSA returns an HTTP 500 `SATOSAUnknownError` — no `code`,
no `error=` query parameter, nothing.

**Cause.** SATOSA's core `user_id_from_attrs` lookup (`satosa/base.py`
`_auth_resp_callback_func`) performs an **unguarded** dict access
(`internal_response.attributes[attr]`). With the seed attribute absent it raises an
uncaught `KeyError`, caught only by the generic WSGI handler and turned into a 500.
This is an upstream SATOSA integration gap, not a lab misconfiguration.

**Fix.** No SATOSA-side code change (upstream behavior, out of repo control). The
correct handling is on the consuming side: expect and catch the HTTP 5xx on the ACS
POST for such a persona and classify it as a valid **fail-closed** signal rather
than a crash. The security property still holds: no durable subject, no tokens,
ever, for that persona. A 500 here is a known SATOSA behavior, not your own bug.

### Companion rule — the durable subject is `voperson_id`, never `sub`

SATOSA's OIDC frontend emits a pairwise-hashed `sub` per relying party
(`HashBasedSubjectIdentifierFactory`) by design; this SATOSA version has **no**
`sub_mirror_subject` option at all. The durable identifier is carried on the
separate `voperson_id` OIDC claim, released via the
`voperson_id.openid: [voperson_id]` mapping.

Do not conflate the two YAML keys:

- `user_id_from_attrs: [voperson_id]` seeds SATOSA's internal subject id, which
  feeds the hashed `sub` — **orthogonal** to the durable value.
- `attributes.voperson_id.openid: [voperson_id]` **releases the actual durable
  value** as its own distinct OIDC claim.

**Hard constraint for any SATOSA-fronted deployment:** never key account-linking off
`sub` — it is a per-RP pairwise hash. Always require and key off `voperson_id` (or
your chosen durable-identifier claim), check it first (`required_subject_claims`
ordering puts `voperson_id` before `sub`), and treat its absence as fail-closed, not
fallback-to-`sub`.

---

## 12. Attribute-registry asymmetry confirmed at BOTH ends (the cross-lab lesson)

**Symptom.** `voPersonID` reaches neither the assertion (IdP side) nor the OIDC
claim (proxy side) with zero config, while `eduPersonEntitlement` /
`eduPersonScopedAffiliation` / `mail` / `displayName` "just work" on both.

**Cause — IdP side.** Shibboleth's built-in transcoding registry
(`conf/attributes/eduPerson.xml` + `inetOrgPerson.xml`, confirmed by extracting the
real files from `idp-conf-impl-5.2.3.jar`) covers the four classic attributes with
zero encoder config — but has **no entry anywhere** for `voPersonID` (grepping every
shipped registry file for `voPerson` / `25178.4.1.6` matched only unrelated SCHAC
attributes sharing the same enterprise number).

**Cause — proxy side.** pysaml2's bundled converter maps
([sections 2](#2-why-internal_attributesyaml-is-the-load-bearing-mediation-surface)
and [4](#4-vopersonid-needs-a-custom-pysaml2-converter--and-it-is-a-two-fix-problem))
likewise cover the four classics and lack `voPersonID`.

**Fix — IdP side.** Add a custom transcoding rule (a
`conf/attributes/custom/*.properties` overlay with `id=voPersonID`,
`transcoder=SAML2StringTranscoder`, `saml2.name=urn:oid:1.3.6.1.4.1.25178.4.1.6`).

**Fix — proxy side.** The custom pysaml2 converter from
[section 4](#4-vopersonid-needs-a-custom-pysaml2-converter--and-it-is-a-two-fix-problem).

**The one takeaway to remember:** if a non-classic REFEDS/AARC attribute (like
`voPersonID`) isn't reaching your OIDC claim, check **both ends** — the IdP
transcoding registry and the proxy converter. They are two unrelated codebases with
no shared attribute-name authority, and each needs its own explicit custom rule.

---

## 13. Operational gotchas (so a correct fix actually takes effect)

- **Stale-volume trap (SATOSA base image).** The base image declares
  `VOLUME /opt/satosa/etc`. Config baked in via `COPY` is adopted into an anonymous
  volume the *first* time a container is created; a later `--force-recreate`
  **without** `-v` silently reuses the stale volume, so a correct config fix appears
  to have no effect. Always tear down with `docker compose down -v` before
  rebuilding when SATOSA config changed; never rely on `--force-recreate` alone.
- **YAML folded-scalar `IndentationError` (SATOSA healthcheck).** A `>-` folded
  block scalar wrapping a `python3 -c "..."` healthcheck injects a leading space and
  produces a Python `IndentationError` on every healthcheck attempt. Write a
  multi-statement healthcheck as a single quoted flow-scalar string, not a folded
  block.
- **XML comment `--` trap (Shibboleth config).** The `--` sequence is illegal inside
  `<!-- -->` XML comments and produced `SAXParseException`s across `idp-context.xml`,
  `attribute-filter.xml`, `metadata-providers.xml`, `attribute-resolver.xml`,
  `password-authn-config.xml`, and `relying-party.xml`. Never put a literal `--`
  inside an XML comment block; it fails at parse time, not authoring time. (CDATA /
  JS-comment `--` is unaffected.)
- **Metadata bootstrap ordering.** When two federation parties must mutually trust
  each other's metadata and one depends on the other's healthcheck to start first,
  prefer a **static, certificate-free flatfile** trust entry for the direction whose
  target has no rotating credential, and reserve a **live metadata fetch** for the
  direction with a genuinely rotating credential — and only when a compose
  `depends_on: service_healthy` guarantee protects the fetch. On the Shibboleth
  side, the consumer's `FilesystemMetadataProvider` can use
  `failFastInitialization="false"` + a bounded background refresh loop
  (`minRefreshDelay` / `maxRefreshDelay`) so it boots before the peer's metadata file
  exists. A naive live-fetch-in-both-directions design deadlocks on a circular boot
  dependency.

---

## 14. Synthetic personas (test fixtures, not accounts)

The six personas referenced throughout are **synthetic fixtures**, reused unchanged
from an earlier attribute-release lab. They are not real accounts:
`alice-researcher`, `bob-admin`, `carol-no-entitlement`, `dave-missing-id`,
`erin-resource`, `frank-unknown`.

**"Entitlement present in the claim but no group created" is expected, not a SATOSA
bug.** SATOSA transports every entitlement string byte-for-byte (`MICRO_SERVICES: []`,
straight-through, no rewriting). The group / not-a-group decision is made
**downstream by the claim parser**, after the proxy hop. Two correct-but-surprising
outcomes:

- `erin-resource` carries a capability URN (a `:res:` value, not a `:group:` value).
  It survives the full SAML→OIDC translation as a claim value but creates **no**
  trusted local group.
- `frank-unknown` carries a syntactically valid `:group:` URN in a **foreign
  namespace** (not the parser's default). It survives as a claim value but creates
  no trusted local group, by namespace-scoping design.

Takeaway: a surviving entitlement string with no resulting group is a downstream
parser decision (capability-vs-group class, and namespace trust) — not a SATOSA
mediation failure. Don't go hunting in SATOSA config for it.

---

## 15. Not production guidance

This guide covers the `local_runtime_tested` proof surface of RFIC-LAB-06 and
RFIC-LAB-06b only — a self-hosted, synthetic SAML IdP (SimpleSAMLphp in LAB-06; a
Shibboleth IdP in LAB-06b) releasing attributes through a real, pinned-digest
SATOSA proxy to a synthetic in-script OIDC client. It does not claim production
proxy readiness, federation membership, metadata registration, or Sirtfi / REFEDS
certification.

This repository is an **unofficial, offline helper layer** (see
[`../DISCLAIMER.md`](../DISCLAIMER.md)). Do not treat this repository as: official
deployment guidance, a supported connector release, a security certification, a
replacement for local IAM review, or a production-ready integration package.

### Non-claims

- No production, institutional, or federation IdP / SP / proxy was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi, REFEDS R&S, or REFEDS CoCo certification is claimed.
- No production Shibboleth readiness, no production proxy readiness; no replacement
  for a deployer's own metadata, privacy, key-management, or incident-response
  obligations. These labs use no LDAP, no HTML Local Storage session-hardening
  review, no consent flow, and no production authentication backend — each is a
  minimal, disposable, single-purpose test harness.
- The downstream SP is a synthetic in-script OIDC client; a full second product SP
  is out of scope.
- All persona data (`alice-researcher`, `bob-admin`, `carol-no-entitlement`,
  `dave-missing-id`, `erin-resource`, `frank-unknown`) is synthetic. These are
  fixtures, not real accounts.

### Keys are ephemeral by design

All signing / encryption / sealer / backchannel material (and SATOSA's own TLS /
signing material) is generated **inside the containers only**, at every container
start, and is never written back to the repository. `docker compose down -v`
removes both containers and their volumes. That is why you will find no key files
in this repo — and why nothing here is a key-management reference.

### What a deployer still owns

This guide documents a code-level attribute-mediation property. It does not and
cannot discharge organizational or operational obligations. Every deployment must
be reviewed against the target service version, federation metadata, local
attribute-release policy, and local security requirements — including your own
metadata, privacy review, key management, and incident-response posture.
