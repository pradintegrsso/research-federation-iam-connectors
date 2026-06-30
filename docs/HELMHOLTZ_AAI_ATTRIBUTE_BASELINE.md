# Helmholtz AAI Attribute Baseline

STATE: CURRENT
AUTHORITY: REPO_LOCAL
LAST_VERIFIED: 2026-06-30

This note captures the attribute nuance that matters for the connector roadmap:
successful research-federation integration is not just "OIDC login works". A
service needs the right identifier, profile, affiliation, and authorization
claims, and different applications consume those claims differently.

This is an implementation note for this repository, not an official Helmholtz
AAI document and not a federation compliance claim.

## Official Attribute Baseline

The HIFIS Helmholtz AAI documentation says Helmholtz AAI consumes a small set of
attributes from Identity Providers. It generally requests the REFEDS Research &
Scholarship attribute set; if an IdP releases those attributes, login works out
of the box. It also describes assurance using the REFEDS Assurance Framework.

For R&S, the HIFIS page summarizes mandatory release in three practical buckets:

1. user identifier,
2. person name,
3. email address.

It lists affiliation as optional in the R&S baseline.

For attributes provided by Helmholtz ID to services, the same HIFIS page lists,
among others:

- `email` and `email_verified`,
- `name`, `given_name`, `family_name`,
- `eduperson_scoped_affiliation`,
- `voperson_id`,
- `entitlements`,
- `eduperson_assurance`.

It explicitly describes `voperson_id` as the unique user identifier at Helmholtz
ID and explains why email and upstream institution identifiers are not reliable
stable account-linking keys.

Source:

- HIFIS documentation: `https://hifis.net/doc/helmholtz-aai/attributes/`

## LimeSurvey Plugin Evidence

The source-mapped `AuthHelmholtzAAI` LimeSurvey plugin uses a configurable claim
map. Its defaults are:

| Plugin setting | Default claim | Purpose |
|---|---|---|
| `authuser_id` | `sub` | local LimeSurvey identifier |
| `authuser_entitlements` | `eduperson_entitlement` | authorization / group information |
| `authuser_display_name` | `display_name` | local display name |
| `authuser_email` | `email` | local email |
| `authuser_email_verified` | `email_verified` | controls whether real email is accepted |
| `authuser_email_dummy` | empty | fallback email if verification is false |
| `required_entitlements` | empty | mandatory configured entitlements; evaluated as logical OR |

The plugin then constructs an authenticated user from those claims, strips the
`#authority` suffix from user entitlements, intersects them with configured
`required_entitlements`, and derives local LimeSurvey groups from the matched
entitlement after `:group:`.

Local source anchors:

- `connectors/limesurvey/upstream_source/AuthHelmholtzAAI/AuthHelmholtzAAI.php`
- `connectors/limesurvey/upstream_source/AuthHelmholtzAAI/README.md`

## Repository Implications

1. **Do not treat OIDC `sub` as enough for every lab.** The generic claim helper
   may allow `sub` fallback, but Helmholtz-style runtime labs should require
   `voperson_id` when the proof claim is stable research-federation identity.
2. **Profile completeness and authorization are separate.** Name/email may be
   enough to create a local profile, but entitlements are what carry
   application authorization or group membership.
3. **Email verification matters.** LimeSurvey specifically models
   `email_verified` and allows a dummy email fallback. Future runtime labs should
   test verified and unverified email behavior when the target service requires
   an email.
4. **Entitlement matching is application-specific.** LimeSurvey strips the
   `#authority` suffix for matching and derives groups from the required
   entitlement string. JupyterHub uses a different group naming convention.
   Runtime labs must not assume one connector's group mapping applies to another.
5. **Assurance is a separate future dimension.** `eduperson_assurance` is
   available as a scope/claim, but this repository does not yet evaluate REFEDS
   Assurance semantics. A future lab may add an assurance fixture, but it should
   be marked as alignment testing, not certification.

## Suggested Test Personas For Future Labs

Future labs should include at least:

- valid `voperson_id`, verified email, valid entitlement,
- valid `voperson_id`, unverified email, valid entitlement,
- valid `voperson_id`, verified email, no entitlement,
- missing `voperson_id`, valid OIDC `sub`, valid entitlement,
- valid `voperson_id`, entitlement in an unconfigured namespace,
- valid `voperson_id`, resource capability entitlement (`:res:`) that must not be
  parsed as a group entitlement.

These personas preserve the distinction between identity, profile, affiliation,
authorization, and assurance.

