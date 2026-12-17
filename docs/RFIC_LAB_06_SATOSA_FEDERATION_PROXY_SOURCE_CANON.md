# RFIC-LAB-06 Source Canon: SATOSA Federation Proxy (SAML→OIDC claim survival)

STATE: CURRENT
AUTHORITY: REPO_LOCAL
LAST_VERIFIED: 2026-07-01
SCOPE: Official-source seed for the Phase 6 federation-proxy lab. Phased:
6a = SATOSA SAML→OIDC proxy (build first); 6b = add a Shibboleth IdP upstream
(follow-on). This canon governs 6a in full and seeds 6b.

This canon captures the official surfaces that should govern
`RFIC-LAB-06-SATOSA-FEDERATION-PROXY`. It is intentionally narrow: the lab proves
that a synthetic persona's **durable subject** (`voPersonID`) and **AARC-G069
group entitlement**, released as SAML attributes by an upstream IdP, survive
translation through a real SATOSA proxy and parse into the correct **OIDC** RFIC
claims + group on the downstream side. It claims no federation membership, no
metadata registration, no trust-framework certification, and no production proxy
readiness.

## Why this lab exists (thesis)

Every prior RFIC runtime lab tested the claim contract at a single endpoint
(OIDC in LAB-01/03, SAML in LAB-02, admin-import in LAB-04, proxy-header in
LAB-05). The AARC Blueprint Architecture that research federations actually run
places an **IdP/SP proxy** between upstream IdPs and downstream SPs; that proxy
translates protocol *and* mediates attributes, and it is exactly where durable
subjects and entitlements are dropped, renamed, or mangled. LAB-06 proves the
RFIC claim contract is **transport-agnostic** by driving a real SAML→OIDC
translation and re-parsing the result. It also records **where attribute
mediation happens** — the single most deployment-relevant fact a proxy hides.

## Source anchors

| ID | Surface | Official source | Use in RFIC-LAB-06 |
|---|---|---|---|
| SAT-01 | SATOSA overview + proxy model | [IdentityPython/SATOSA](https://github.com/IdentityPython/SATOSA) `doc/README.md` | Confirms the frontend (faces downstream SP) / backend (faces upstream IdP) direction and the proxy data flow. |
| SAT-02 | Main proxy config | `proxy_conf.yaml` (`BASE`, `FRONTEND_MODULES`, `BACKEND_MODULES`, `MICRO_SERVICES`, `CUSTOM_PLUGIN_MODULE_PATHS`, `INTERNAL_ATTRIBUTES`) | Wires the OIDC frontend + SAML2 backend + attribute schema for the lab. |
| SAT-03 | Internal attribute schema + mapping | `internal_attributes.yaml` (`attributes`, `user_id_from_attrs`, `user_id_to_attr`, per-profile `saml`/`openid` maps) | THE mediation surface: maps SAML `voPersonID`/`eduPersonEntitlement` → internal names → OIDC `voperson_id`/`eduperson_entitlement` claims. This is what the proof pins. |
| SAT-04 | SAML2 backend (SATOSA as SP toward the IdP) | `saml2_backend.yaml.example` (`sp_config`, `metadata["local"]` / `metadata["remote"]`) | SATOSA consumes the upstream IdP's SAML metadata and behaves as a SAML SP. |
| SAT-05 | OpenID Connect frontend (SATOSA as OP toward the SP) | `openid_connect_frontend.yaml.example` (`client_db_path` JSON / `client_db_uri`, signing keys, provider config) | SATOSA publishes OIDC discovery + issues tokens to the synthetic downstream SP; the SP client is registered by client_id. |
| SAT-06 | Microservices (optional attribute transforms) | `MICRO_SERVICES` in `proxy_conf.yaml`, `example/plugins/microservices/` | Only if an explicit entitlement transform is needed; default is a straight-through map (kept minimal for the proof). |
| SSP-* | Upstream SAML IdP | RFIC-LAB-02 `labs/simplesamlphp-attribute-release/` | Reused as the upstream IdP: already releases synthetic `voPersonID` + AARC-G069 `eduPersonEntitlement` under URI NameFormat. |
| RFIC-01 | RFIC claim parser | `src/research_federation_iam/claims.py` | The downstream OIDC SP feeds `normalize_claims` (+ `entitlement_to_group_name`) exactly as LAB-01/03 do. |
| RFIC-02 | Helmholtz AAI attribute baseline | `docs/HELMHOLTZ_AAI_ATTRIBUTE_BASELINE.md` | Preserves the identifier / profile / affiliation / entitlement / assurance distinction across the translation. |
| SHIB-01 | (6b only) Shibboleth IdP | [shibboleth.net](https://shibboleth.net/) IdP docs | 6b swaps/adds a real Shibboleth IdP upstream for heavier academic-SAML realism. Seeded here, specified fully in a 6b addendum. |

## Topology (6a)

```
synthetic OIDC SP (in-script test client)
        │  OIDC authorization-code
        ▼
SATOSA  ── OIDC frontend (OP)  ──┐
        └─ SAML2 backend (SP)  ──┘  internal_attributes.yaml mediates
        │  SAML2 SP-initiated SSO
        ▼
SimpleSAMLphp IdP  (reused from LAB-02, synthetic personas)
```

- Distinct hostnames via `*.localtest.me` (→127.0.0.1), as in LAB-02/03/05:
  `idp.localtest.me`, `satosa.localtest.me`, downstream SP is in-script.
- All three parties exchange **local** metadata only. No eduGAIN, no remote
  metadata feed, no federation registration.

## Design implications

1. **Direction is fixed by SATOSA's model (SAT-01).** Upstream is SAML → SATOSA
   needs a **SAML2 backend**; downstream is OIDC → SATOSA needs an **OIDC
   frontend**. Do not invert these.
2. **`internal_attributes.yaml` is the proof surface (SAT-03).** The durable
   subject rides on the **`voperson_id` OIDC claim** (mapped from the SAML
   `voPersonID` attribute through the internal schema), and
   `eduPersonEntitlement` maps to the internal entitlement name and out to the
   OIDC `eduperson_entitlement` claim. The receipt must state exactly which
   internal names carried each value.
3. **Do NOT assert `sub == voPersonID` (operator guardrail, 2026-07-01).**
   SATOSA's OIDC frontend hashes `sub` by default (privacy-preserving pairwise
   subject) unless `sub_mirror_public: true` (public subject type, SATOSA 8.2.0 or newer) is set with a fixed `sub_hash_salt`.
   The durable-subject proof is therefore: **`voperson_id` survives as an OIDC
   claim, and `normalize_claims` returns it as `subject_key`** — the RFIC parser
   reads `voperson_id` first by design, and that is the AARC/research-federation
   durable identifier anyway (the OIDC `sub` is a per-client pairwise id). LAB-06
   6a does NOT enable `sub_mirror_public`; it leaves `sub` hashed and asserts on
   `voperson_id`. If a future lab wants `sub` to mirror the upstream subject, pin
   `sub_mirror_public: true` (public subject type, SATOSA 8.2.0 or newer) + a fixed `sub_hash_salt` intentionally and document
   it. `user_id_from_attrs: [voperson_id]` may still seed SATOSA's internal
   user_id (feeding the hashed `sub`); that is orthogonal to the claim-survival
   proof.
4. **Two metadata exchanges, both local (SAT-04/05).** (a) SATOSA backend trusts
   the SSP IdP via `metadata["local"]`; the SSP IdP trusts the SATOSA SP. (b) The
   synthetic OIDC SP is registered with the SATOSA frontend via `client_db_path`.
   These are the fiddly parts; pin them in committed files, generate signing
   material at container start only.
5. **Reuse LAB-02 unchanged where possible.** The SSP IdP already releases the
   right SAML attributes; LAB-06 adds SATOSA + the downstream OIDC client, it does
   not re-implement the IdP.
6. **The downstream SP is a synthetic in-script OIDC client**, mirroring LAB-02's
   synthetic SP: it completes the OIDC code flow against SATOSA and feeds the
   released claims into `normalize_claims`. A full second product SP is out of
   scope for 6a.
7. **Straight-through mediation first.** 6a maps attributes 1:1 (no entitlement
   rewriting). Any transform (e.g. namespace remap) is a later microservice
   (SAT-06) with its own explicit test; do not hide a transform in 6a.
8. **Fail-closed survives translation.** The persona with no `voPersonID` must
   produce no durable subject downstream; the RFIC parser fails closed exactly as
   in LAB-01/02/03.

## Required synthetic personas (reuse LAB-02's six)

| Persona | Expected outcome after SAML→OIDC translation |
|---|---|
| `alice-researcher` | `voperson_id` survives as durable subject; `project:team` group entitlement → `project/team` group downstream |
| `bob-admin` | role entitlement preserved through the proxy (`project_admin`), not collapsed |
| `carol-no-entitlement` | identity survives; authorization valid-empty |
| `dave-missing-id` | no `voPersonID` released → no durable subject downstream → RFIC fails closed |
| `erin-resource` | `:res:` capability survives but is not a group downstream |
| `frank-unknown` | foreign-namespace entitlement survives but creates no trusted local group downstream |

## Required attribute mediation (what `internal_attributes.yaml` must encode)

Minimum, expressed in SATOSA internal names (illustrative — pin the exact names
in the committed file):

- SAML `urn:oid:1.3.6.1.4.1.25178.4.1.6` (voPersonID) → internal `voperson_id`
  → OIDC claim `voperson_id`; also `user_id_from_attrs: [voperson_id]`.
- SAML `urn:oid:1.3.6.1.4.1.5923.1.1.1.7` (eduPersonEntitlement) → internal
  `entitlement` → OIDC claim `eduperson_entitlement`.
- SAML `mail`, `displayName`, `eduPersonScopedAffiliation` → internal
  `mail`/`displayname`/`affiliation` → OIDC `email`/`name`/
  `eduperson_scoped_affiliation`.

The receipt must say which layer performed each mapping (SATOSA internal schema
vs the RFIC parser).

## EP seeds (6a)

### EP-01 — Source-anchored lab spec
`labs/satosa-federation-proxy/README.md`: topology, hostnames, containers,
reuse of the LAB-02 IdP, the two metadata exchanges, personas, mediation table,
non-claims, teardown. Names proof state `local_runtime_tested` only after the
runtime smoke passes.

### EP-02 — SATOSA proxy config
Pinned SATOSA image (exact tag). `proxy_conf.yaml` + `internal_attributes.yaml`
+ `plugins/backends/saml2_backend.yaml` (SP toward the SSP IdP) +
`plugins/frontends/openid_connect_frontend.yaml` (OP toward the synthetic SP) +
the downstream client JSON. Signing material generated at container start,
never committed. No real entityIDs, issuers, users, or secrets.

### EP-03 — Metadata wiring
SATOSA backend ← SSP IdP metadata (`metadata["local"]`); SSP IdP ← SATOSA SP
metadata; synthetic OIDC SP registered with the SATOSA frontend
(`client_db_path`). All local, all synthetic.

### EP-04 — Smoke (headless two-hop flow)
`smoke.py`: `--self-test` (validate committed assets, Docker-free, in the core
suite) + runtime mode driving the synthetic OIDC SP → SATOSA (OIDC) → SATOSA
(SAML) → SSP IdP exampleauth login → back through SATOSA → OIDC userinfo →
`normalize_claims`. Grades: `proxy_up` → `saml_backend_wired` →
`oidc_frontend_wired` → `local_runtime_tested` (all personas `match=true`).
Never prints keys, secrets, or cookies; XXE-guarded on any XML parse.

### EP-05 — Tests + receipt
Deterministic invariants (`tests/test_lab06_satosa.py`) + a receipt recording
exact reproduce commands, the mediation table, proof state, and non-claims.
`bash validate.sh` stays Docker-free (lab firewalled, ROADMAP Principle 6).

## Phase 6b seed (Shibboleth IdP)

After 6a is `local_runtime_tested`, 6b replaces (or adds alongside) the SSP IdP
with a real **Shibboleth IdP** upstream to exercise heavier academic-SAML
behaviour (attribute-resolver, attribute-filter, persistent NameID). The SATOSA
backend + `internal_attributes.yaml` should need only metadata + attribute-name
adjustments, not a redesign — that reuse is itself a 6b finding. A 6b addendum
canon will pin the Shibboleth `idp.properties`, `attribute-resolver.xml`, and
`attribute-filter.xml` surfaces. 6b is JVM-heavy and config-dense; treat it as a
separate multi-iteration build.

## Stop conditions

Stop and report (do not green-wash) if:

- A real institutional IdP, SP, federation metadata feed, or production proxy
  would be required.
- A real user, email, institution identifier, entityID, certificate, private
  key, or secret would need to be committed.
- Claims can only be made to "survive" by disabling SAML/OIDC validation or
  trusting all remote parties.
- The durable subject cannot be carried across the translation without inventing
  an identifier the upstream IdP did not release.
- The implementation starts reading survey, ticket, course, license, notebook,
  lab, clinical, patient, specimen, result, or report data.
- A login succeeds but the released claims cannot be inspected or bridged into
  the RFIC claim contract on the OIDC side.

## Non-claims

- No federation membership; not affiliated with AARC, GÉANT, eduGAIN, REFEDS,
  HIFIS, Helmholtz, KIT, SUNET, or Shibboleth Consortium.
- No metadata registration, no trust-framework certification, no Sirtfi / REFEDS
  R&S assertion.
- No production proxy readiness; no replacement for a deployer's own metadata,
  privacy, and incident-response obligations.
- No survey / ticket / course / license / notebook / lab / clinical / patient /
  specimen / result / report data is read or generated.
