# RFIC-LAB-02 Source Canon: SimpleSAMLphp Attribute Release

STATE: CURRENT
AUTHORITY: REPO_LOCAL
LAST_VERIFIED: 2026-06-30
SCOPE: Official-source seed for the second local-runtime lab.

This canon captures the official documentation surfaces that should govern
`RFIC-LAB-02-SIMPLESAMLPHP-ATTRIBUTE-RELEASE`. It is intentionally narrow: the
lab should prove local SAML attribute release and RFIC claim parsing with
synthetic users, without claiming federation membership, Sirtfi compliance,
REFEDS certification, or production SAML readiness.

## Source Anchors

| ID | Surface | Official source | Use in RFIC-LAB-02 |
|---|---|---|---|
| SSP-01 | Installation and configuration baseline | [SimpleSAMLphp installation and configuration](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-install.md) | Confirms current runtime prerequisites, PHP version expectations, and configuration-directory behavior. |
| SSP-02 | IdP enablement | [SimpleSAMLphp Identity Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-idp.md) | Governs enabling `enable.saml20-idp`, choosing an authentication source, and configuring hosted IdP metadata. |
| SSP-03 | Authentication sources | [SimpleSAMLphp Identity Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-idp.md) | Governs `config/authsources.php`, including the local `exampleauth:UserPass` source used for synthetic users and attributes. |
| SSP-04 | Hosted IdP metadata | [SimpleSAMLphp Identity Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-idp.md) | Governs `metadata/saml20-idp-hosted.php`, including signing key/certificate and `auth` source binding. |
| SSP-05 | Attribute NameFormat | [SimpleSAMLphp Identity Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-idp.md) | Captures the recommendation to use URI NameFormat and `core:AttributeMap` for interoperable SAML attributes. |
| SSP-06 | IdP trust in remote SPs | [SimpleSAMLphp Identity Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-idp.md) | Governs `metadata/saml20-sp-remote.php` for the SPs the local IdP may release assertions to. |
| SSP-07 | SP authentication source | [SimpleSAMLphp Service Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-sp.md) | Governs configuring a SimpleSAMLphp SP in `config/authsources.php` with `saml:SP` and a stable `entityID`. |
| SSP-08 | SP trust in remote IdPs | [SimpleSAMLphp Service Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-sp.md) | Governs `metadata/saml20-idp-remote.php`, the remote IdP certificate, and the warning to remove IdPs that are not used. |
| SSP-09 | Metadata exchange | [SimpleSAMLphp Service Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-sp.md) | Governs SP/IdP metadata exchange, metadata converter use, and the difference between local metadata and federation metadata. |
| SSP-10 | SP test page / attributes | [SimpleSAMLphp Service Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-sp.md) | Governs using the admin test-authentication-source page and verifying returned attributes. |
| SSP-11 | SP API attribute access | [SimpleSAMLphp Service Provider QuickStart](https://raw.githubusercontent.com/simplesamlphp/simplesamlphp/master/docs/simplesamlphp-sp.md) | Governs `SimpleSAML\Auth\Simple`, `requireAuth()`, and `getAttributes()` for app-facing attribute consumption. |
| RFIC-01 | RFIC claim parser | `src/research_federation_iam/claims.py` | Existing local parser for durable subject and AARC-G069-style entitlement handling. |
| RFIC-02 | Helmholtz AAI attribute baseline | `docs/HELMHOLTZ_AAI_ATTRIBUTE_BASELINE.md` | Provides the identifier/profile/affiliation/entitlement/assurance distinction future SAML labs must preserve. |

## Design Implications

1. **Use SimpleSAMLphp as both lab IdP and lab SP first.** Official IdP docs say
   the simplest way to test an IdP is to configure a SimpleSAMLphp SP on the
   same machine, with different hostnames. That gives a self-contained
   attribute-release proof before integrating a separate target service.
2. **Keep IdP and SP hostnames distinct.** The official IdP guide warns that a
   co-located IdP and SP must use different hostnames to avoid cookie
   interference.
3. **Start with `exampleauth:UserPass`.** It is documented as a simple
   dependency-light authentication source and can emit synthetic user
   attributes directly from `config/authsources.php`.
4. **Model SAML attributes as arrays.** The SP guide describes returned
   attributes as arrays, including single-valued attributes. Tests must not
   flatten too early.
5. **Use URI NameFormat for new SAML attributes.** The IdP guide recommends the
   SAML 2 interoperable URI NameFormat path, with `core:AttributeMap`.
6. **Separate metadata trust from claim parsing.** The SP trusts remote IdPs via
   `metadata/saml20-idp-remote.php`; the IdP trusts remote SPs via
   `metadata/saml20-sp-remote.php`. RFIC's parser should consume attributes only
   after this metadata boundary is configured.
7. **Do not imply federation metadata registration.** Local metadata exchange is
   not federation membership, automated metadata refresh, Sirtfi, REFEDS R&S, or
   edugain validation.
8. **Preserve AARC-G069 semantics.** Entitlement strings should include group and
   role examples, resource capability examples, and unknown-namespace examples.

## Required Synthetic Personas

| Persona | Purpose | Expected outcome |
|---|---|---|
| `alice-researcher` | Valid persistent identifier, verified email-style profile, affiliation, and project entitlement. | Attribute set parses; group entitlement is accepted. |
| `bob-admin` | Valid persistent identifier and role entitlement. | Role-bearing entitlement parses without collapsing into a plain group. |
| `carol-no-entitlement` | Valid identity/profile attributes but no recognized entitlement. | Identity parses; authorization is valid-empty. |
| `dave-missing-id` | Profile and entitlement present but durable subject missing. | RFIC helper fails closed for stable identity proof. |
| `erin-resource-entitlement` | Valid identity plus `:res:` entitlement. | Resource entitlement is preserved or rejected explicitly, not misread as a group. |
| `frank-unknown-namespace` | Valid identity plus entitlement from an unconfigured namespace. | Unknown namespace does not create a trusted local group. |

## Required Attribute Families

Minimum local SAML attribute set:

- persistent identifier mapped to RFIC durable subject,
- display name / common name,
- email address,
- affiliation,
- AARC-G069-style entitlement values,
- optional assurance value for future alignment tests.

The lab should include both SAML-style attribute names and RFIC-normalized claim
keys where appropriate. The receipt must say which layer performed the mapping.

## EP Seeds

### EP-01 — Source-anchored lab spec

Create `labs/simplesamlphp-attribute-release/README.md` describing topology,
hostnames, containers, synthetic users, attributes, metadata files, non-claims,
and teardown.

Acceptance:

- Mentions all source anchors above.
- Names proof state as `local_runtime_tested` only after smoke passes.
- Explicitly says no production federation, institutional IdP, metadata
  registration, or target service was contacted.

### EP-02 — SimpleSAMLphp IdP config

Create synthetic IdP configuration with `enable.saml20-idp`, `exampleauth`, a
hosted IdP metadata file, and local signing material generated only for the lab.

Acceptance:

- No real federation entity IDs.
- No real users, emails, institutions, or secrets.
- IdP and SP hostnames are distinct.
- `metadata/saml20-idp-hosted.php` binds to the synthetic auth source.

### EP-03 — SimpleSAMLphp SP config

Create a local SP configuration and metadata trust link to the synthetic IdP.

Acceptance:

- `config/authsources.php` contains a `saml:SP` entry with a stable synthetic
  `entityID`.
- `metadata/saml20-idp-remote.php` contains only the synthetic lab IdP.
- No broad federation metadata import is configured.

### EP-04 — Attribute mapping and parser bridge

Create a small lab helper that converts SimpleSAMLphp-returned attribute arrays
into RFIC's claim contract and feeds the existing claim parser.

Acceptance:

- Single-valued SAML attributes remain array-aware at the boundary.
- Missing durable subject fails closed.
- Group, role, unknown namespace, and resource entitlement cases are tested.

### EP-05 — Smoke script

Create a local smoke script that verifies IdP/SP health, metadata endpoints,
synthetic auth-source attributes, and RFIC parser output.

Acceptance:

- Script can run without external federation contact.
- Script never prints private keys, generated secrets, or cookies.
- Script produces machine-readable output.

### EP-06 — Runtime tests and receipt

Add shape/invariant tests and write a receipt after a successful local run.

Acceptance:

- `bash validate.sh` remains deterministic and does not require Docker.
- Optional runtime command is documented separately.
- Receipt records exact commands, source anchors, proof state, and non-claims.

## Stop Conditions

Stop and report instead of continuing if:

- The lab requires a real institutional IdP, SP, federation metadata feed, or
  production service.
- A real user, email, institution identifier, entityID, certificate, private key,
  or secret would need to be committed.
- IdP and SP can only run under the same hostname.
- Attribute proof requires disabling SAML validation or trusting all remote IdPs.
- The implementation starts reading survey, ticket, course, license, notebook,
  lab, clinical, patient, specimen, result, or report data.
- A SAML login succeeds but returned attributes cannot be inspected or bridged
  into the RFIC claim contract.
