# RFIC-LAB-06b — SATOSA Federation Proxy with a Real Shibboleth IdP Upstream

Local-runtime lab proving RFIC-LAB-06's own thesis (SAML→OIDC claim
survival through a real SATOSA proxy) generalizes to a second, heavier,
academic-grade upstream SAML IdP implementation: **Shibboleth Identity
Provider 5.x**, in place of 6a's SimpleSAMLphp. Same six RFIC-LAB-02
synthetic personas, same durable subject (`voPersonID`), same AARC-G069
group entitlement, same downstream RFIC claim contract.

This lab is **opt-in** and **firewalled from the deterministic core** (ROADMAP
Principle 6). `bash validate.sh` at the repo root never builds or runs this
lab; it only runs the offline self-test.

## Source anchors

Built from the RFIC-LAB-06 source canon's own "Phase 6b seed"
(`docs/RFIC_LAB_06_SATOSA_FEDERATION_PROXY_SOURCE_CANON.md`), which pins
`SHIB-01` (shibboleth.net IdP docs) as the official source for this phase.
Reuses SATOSA's config from 6a nearly unchanged (SAT-01..06) and the RFIC
claim parser (RFIC-01) exactly as before.

## Why this lab exists

6a proved the claim contract survives a real SAML→OIDC proxy translation
against SimpleSAMLphp — a lightweight, PHP-based IdP with a flat-file
synthetic-user auth source. Shibboleth IdP is the heavier, JVM-based,
academic-federation-standard IdP implementation (attribute resolver with a
real transcoding/attribute-registry layer, JAAS-based authentication, a full
Spring-driven webflow login UI). Proving the same mediation survives a
*second*, architecturally very different upstream IdP is the actual finding:
SATOSA's own config needed **no redesign** — only a retargeted metadata URL,
a different BASE hostname/port, and (empirically, see the runtime receipt)
the exact same custom `voPersonID` attribute-converter map already built for
6a. That reuse-with-trivial-retarget is itself the deployment-relevant fact
this lab surfaces, exactly as the canon's Phase 6b seed predicted.

## Topology

```
synthetic OIDC SP (in-script test client, smoke.py)
        │  OIDC authorization-code (HTTPS)
        ▼
SATOSA  ── OIDC frontend (OP)  ──┐
        └─ SAML2 backend (SP)  ──┘  internal_attributes.yaml mediates (unchanged from 6a)
        │  SAML2 SP-initiated SSO (HTTPS, browser-mediated)
        ▼
Shibboleth Identity Provider 5.x  (real, pinned official distribution, synthetic personas)
```

| Component | Where | Hostname |
|---|---|---|
| Shibboleth IdP 5.2.3 | `idp/` Docker build, installed fresh at container start | `idp-shib.localtest.me:443` → 127.0.0.1 (browser-facing HTTPS); internal plain HTTP on 8080 for SATOSA's own metadata fetch only |
| SATOSA proxy | `satosa/` Docker build, pinned `satosa/satosa` image digest, reused from 6a | `satosa-shib.localtest.me:8446` → 127.0.0.1 |
| Downstream OIDC SP | synthetic in-script test client in `smoke.py` | n/a — consumes the released tokens/claims directly |

`*.localtest.me` resolves to `127.0.0.1` with no `/etc/hosts` edit. **This lab
first tried plain HTTP for the Shibboleth IdP** (matching RFIC-LAB-02's
SimpleSAMLphp posture in 6a) and had to change course: install.sh's own
metadata generator hardcodes every SAML2 endpoint Location (SSO, SLO, ...) to
a bare `https://<idp.host.name>` with **no port at all**, regardless of the
literal scheme/port given in `idp.entityID` (empirically confirmed — an
explicit `https://...:8445` entityID still produced a portless Location). An
absent port means "default port for the scheme," so the browser-mediated SSO
redirect `smoke.py` follows can only land correctly if the IdP is actually
reachable on 443. The IdP therefore runs both a plain HTTP connector
(internal-only, port 8080, used solely for SATOSA's own metadata fetch over
the compose network) and an HTTPS connector on 8443 mapped to host port 443,
with a fresh self-signed keystore generated at container start. This is a
real, deployment-relevant finding in its own right: Shibboleth's own tooling
assumes a production-shaped HTTPS deployment far more rigidly than
SimpleSAMLphp or SATOSA do — it does not treat "http://" in the entityID as
a hint to build endpoint URLs on that scheme/port; it always assumes the SAML
standard's own implicit-port convention.

## The Shibboleth IdP build (the heaviest part of this lab)

- **Pinned official distribution**: `shibboleth-identity-provider-5.2.3.tar.gz`
  direct from `shibboleth.net`, sha256-verified in `idp/Dockerfile`.
- **Pinned official Jetty runtime**: Eclipse `jetty-home-12.1.10` direct from
  Maven Central, sha256-verified. Confirmed as the correct major version and
  **`ee11`** environment (Jakarta Servlet 6.1) by extracting and reading the
  official Shibboleth JettyBasePlugin's own shipped `webapps/idp.xml`
  (`org.eclipse.jetty.ee11.webapp.WebAppContext`) and `shibboleth.mod`
  (`ee11-annotations`/`ee11-deploy`/`ee11-jsp`/`ee11-jstl`/`ee11-plus`/
  `ee11-servlets`) — the JettyBasePlugin itself could not be installed
  non-interactively (its PGP-signature trust step prompts even under
  `--noPrompt`), so this lab reproduces the same, empirically-confirmed
  module set directly against jetty-home rather than depending on the
  plugin's own installer.
- **Custom JAAS authentication** (`idp/jaas/RficPersonaLoginModule.java`):
  zero external dependencies (only `javax.security.auth.*` from the JDK
  itself). Authenticates the six RFIC-LAB-02 personas against a hardcoded
  in-memory map — the Shibboleth-side equivalent of RFIC-LAB-02's
  `authsources.php`. Compiled at image build time (pure code, no secrets) and
  staged into `edit-webapp/WEB-INF/lib` at container start, per install.sh's
  own documented extension point ("Overlay from edit-webapp to
  webapp.tmp"), then picked up by `bin/build.sh`.
- **Per-persona attributes via a Script DataConnector**
  (`idp/conf-overlay/attribute-resolver.xml`): a single JavaScript
  DataConnector holding the six-persona attribute table (mirroring
  `authsources.php` again), branching on the built-in `uid`
  (`PrincipalName`) AttributeDefinition. Confirmed against the real
  `ScriptedDataConnector$DataConnectorScriptEvaluator` class (disassembled
  from the pinned distribution's own `shib-attribute-resolver-impl-5.2.3.jar`)
  for the exact script-binding contract (`connectorResults`,
  `resolutionContext`, `profileContext`, and each declared
  `InputAttributeDefinition` dependency bound under its own id).
- **The IdP itself is installed fresh at every container start**
  (`idp/entrypoint.sh` runs `install.sh --noPrompt` into an ephemeral,
  never-committed target directory) — signing, encryption, backchannel, and
  sealer keys are generated fresh every run, matching the posture already
  established by every prior RFIC lab. Only the Jetty runtime and this lab's
  own conf overlay + JAAS jar are baked into the image; none of that is
  secret material.

## Synthetic personas (reused from RFIC-LAB-02, unchanged)

| Persona | Expected outcome after SAML→OIDC translation |
|---|---|
| `alice-researcher` | `voperson_id` survives as durable subject; `project:team` entitlement → `project/team` group downstream |
| `bob-admin` | role entitlement preserved (`project_admin`), not collapsed |
| `carol-no-entitlement` | identity survives; authorization valid-empty |
| `dave-missing-id` | no `voPersonID` released (the Script DataConnector adds no attribute for this persona at all) → no durable subject downstream → RFIC fails closed |
| `erin-resource` | `:res:` capability survives but is not a group downstream |
| `frank-unknown` | foreign-namespace entitlement survives but creates no trusted local group downstream |

## Attribute registry asymmetry — the same finding, at a different layer

`idp/conf-overlay/attributes/custom/rfic-lab06b-vopersonid.properties` exists
because Shibboleth's own **built-in** attribute transcoding registry
(`conf/attributes/eduPerson.xml`, `inetOrgPerson.xml` — confirmed by
extracting and reading the real files bundled in
`idp-conf-impl-5.2.3.jar`) already covers `eduPersonEntitlement`,
`eduPersonScopedAffiliation`, `mail`, and `displayName` with zero explicit
encoder configuration — but has **no entry anywhere** for `voPersonID`
(confirmed by grepping every shipped registry file for `voPerson` /
`25178.4.1.6`; only unrelated SCHAC attributes sharing the same Private
Enterprise Number matched). This is the *exact same* asymmetry SATOSA's own
`internal_attributes.yaml` documents on the pysaml2 side for 6a: four classic
eduPerson attributes handled by a bundled library default, one REFEDS/AARC
attribute needing an explicit custom rule. RFIC-LAB-06b empirically
re-confirms this asymmetry at the **other end** of the same SAML→OIDC
translation — a deployment-relevant fact that generalizes across both
IdP implementations tested so far.

## Operator guardrails (carried over from 6a, unchanged)

1. **`sub` is never asserted as the durable subject.** SATOSA's OIDC frontend
   has no `sub_mirror_subject` option; every subject is a
   `HashBasedSubjectIdentifierFactory` pairwise hash. The durable-subject
   proof is: `voperson_id` survives as an OIDC claim, and
   `normalize_claims(..., required_subject_claims=("voperson_id",))` returns
   it as `subject_key`.
2. **Straight-through.** `MICRO_SERVICES: []` on the SATOSA side — no
   entitlement rewriting.

## Run it

Deterministic (no Docker — part of `validate.sh`):

```bash
python3 labs/satosa-shibboleth-federation-proxy/smoke.py --self-test --json
python3 -m pytest tests/test_lab06b_shibboleth.py -q
```

Runtime (Docker), from the lab directory:

```bash
cd labs/satosa-shibboleth-federation-proxy
docker compose up -d --build
python3 smoke.py --json
docker compose down -v
```

The Shibboleth IdP is a full JVM webapp installed fresh at container start —
expect boot latency well beyond 6a's SimpleSAMLphp lab (in practice the first
`docker compose up` still completes within roughly a minute of healthchecks
passing; most of that is install.sh's own key generation + WAR build + Jetty
webapp deployment). The runtime smoke moves the proof state to
`local_runtime_tested` only if every persona check passes. Grades: `proxy_up`
→ `saml_backend_wired` → `oidc_frontend_wired` → `local_runtime_tested`.

**Proof state: `local_runtime_tested`** (2026-07-01), reproduced twice from a
clean `down -v`, all six personas `match=true` both times. Exact reproduce
commands, the mediation table, and six distinct empirical findings (why plain
HTTP didn't work, why assertion encryption had to be disabled, the
localStorage-probe intermediate form, the real vs. legacy DataConnector type
name, Nashorn's missing Rhino-compat globals, and reading the principal
straight from the resolution context) are recorded in
`receipts/RFIC_LAB_06B_RUNTIME_RECEIPT_2026-07-01.md`.

## Non-claims

- No production, institutional, or federation IdP/SP/proxy was contacted.
- No federation metadata feed, eduGAIN import, or metadata registration.
- No Sirtfi, REFEDS R&S, or REFEDS CoCo certification is claimed.
- No production Shibboleth readiness, no production proxy readiness; no
  replacement for a deployer's own metadata, privacy, key-management, or
  incident-response obligations. This lab uses no LDAP, no HTML Local
  Storage session hardening review, no consent flow, and no production
  authentication backend — it is a minimal, disposable, single-purpose test
  harness.
- The downstream SP is a synthetic in-script OIDC client; a full second
  product SP is out of scope.
- No survey, ticket, course, license, notebook, lab, clinical, patient,
  specimen, result, or report data is read or generated.

## Teardown

`docker compose down -v` removes both containers and their volumes. All
Shibboleth signing/encryption/sealer/backchannel material, and SATOSA's own
TLS/signing material, are generated inside their respective containers only,
at every container start, and are never written back to the repo.
