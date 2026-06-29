# Redmine Connector Lane

Status: `dual_scaffold_offline_checked`

This lane carries two Redmine OIDC plugin scaffolds:

1. A **provenance-preserved source scaffold** (reference) extracted from the
   local prior corpus and carrying its upstream license.
2. A **neutral generic scaffold** (original Apache-2.0 work) that re-expresses
   the public Redmine plugin + AARC-G069 pattern with every federation-specific
   value made configurable.

Expected plugin behavior (both scaffolds):

- OmniAuth OIDC login.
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
- Security invariants are preserved (re-authored, not copied): OmniAuth
  middleware after session middleware; POST-only login init (CVE-2015-9284
  class); PKCE + state + nonce; discovery-authoritative endpoints;
  managed-prefix-only group add/remove; JIT provisioning gated by a setting.
- See `NEUTRALIZATION_NOTES.md` in that directory for the full source map and
  neutralization choices.

## Proof boundary (both scaffolds)

- Ruby source files are syntax-checked (`ruby -c`) by the repo test suite when
  Ruby is available locally; ERB/YAML are shape-checked only.
- No Redmine runtime test has been executed in this repo. Neither scaffold
  asserts compatibility with a live Redmine instance.
- Secrets, client IDs, tenant IDs, issuer URLs, and deployment-specific values
  are not stored in this lane.
- This is not a production-validated Redmine plugin package.
