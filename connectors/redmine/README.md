# Redmine Connector Lane

Status: `generic_scaffold_local_runtime_tested`

This lane carries two Redmine OIDC plugin scaffolds:

1. A **provenance-preserved source scaffold** (reference) extracted from the
   local prior corpus and carrying its upstream license.
2. A **neutral generic scaffold** (original Apache-2.0 work) that re-expresses
   the public Redmine plugin + AARC-G069 pattern with every federation-specific
   value made configurable.

Expected plugin behavior:

- Redmine-route OIDC authorization-code login for the neutral generic scaffold.
  The source scaffold still records its original OmniAuth middleware shape as
  read-only provenance.
- Just-in-time account provisioning where local policy allows it.
- Durable account linking via a federation-issued subject key.
- Managed Redmine group synchronization from parsed AARC-G069 entitlements.
- No changes to unmanaged local groups.
- POST-only login initiation and normal Rails/Redmine CSRF handling.

## 1. `source_scaffold/redmine_helmholtz_oidc/` (reference, upstream-licensed)

- A mechanical extraction from the local prior offline implementation-research corpus into
  a provenance-preserving source scaffold.
- `SOURCE_MAP.md` records the local corpus artifact used for extraction.
- This material is **NOT** covered by the repository Apache-2.0 license; it
  retains its own upstream license, as recorded in the repository `NOTICE`.
- Treat it as a read-only reference. Do not modify, move, or delete it.

## 2. `generic_scaffold/redmine_research_federation_oidc/` (neutral, Apache-2.0)

- An **original**, conservatively-authored Redmine OIDC plugin scaffold,
  licensed under the repository Apache-2.0 `LICENSE`.
- It re-expresses two public patterns only: the public Redmine plugin API and
  the public AARC-G069 entitlement format. It is **not** a copy, fork, or
  mechanical find/replace of the upstream-licensed `source_scaffold/`, and it is
  **not affiliated** with HIFIS, Helmholtz, KIT, AARC, GÉANT, or any federation
  operator.
- Every federation-specific value is an operator-configured setting with a
  neutral, documented default:
  - plugin id/name `redmine_research_federation_oidc` /
    "Redmine Research Federation OIDC".
  - `issuer` — required; no provider baked in. An EXAMPLE issuer is shown in the
    settings view, clearly marked as an example.
  - `entitlement_namespace` — the AARC-G069 namespace; the group-sync regex is
    built from this setting (mirrors `claims.py`'s
    `DEFAULT_ENTITLEMENT_NAMESPACE` idea), not hard-coded.
  - `managed_group_prefix` — neutral default `fed-`.
- Security invariants are preserved (re-authored, not copied): POST-only login
  init (CVE-2015-9284 class); PKCE + state + nonce;
  discovery-authoritative endpoints; JWKS-backed ID-token verification with
  issuer/audience checks; managed-prefix-only group add/remove; JIT provisioning
  gated by a setting. The generic scaffold deliberately avoids Rack middleware
  insertion because Redmine 6 / Rails 7.2 freezes the middleware stack before
  Redmine plugins finish loading.
- See `NEUTRALIZATION_NOTES.md` in that directory for the full source map and
  neutralization choices.

## Proof boundary (both scaffolds)

- The neutral generic scaffold is runtime-tested in
  `labs/redmine-oidc/` against Redmine 6, PostgreSQL 16, and synthetic
  Keycloak 26.3. Proof state: `local_runtime_tested` for login, durable subject,
  and `fed-*` group sync in the local lab.
- The upstream-licensed source scaffold remains read-only provenance and is not
  runtime-validated here.
- Secrets, client IDs, tenant IDs, issuer URLs, and deployment-specific values
  are not stored in this lane.
- This is not a production-validated Redmine plugin package.
