# Shareability Threshold

Do not sync this repository to public GitHub until all hard gates below are met.

## Hard Gates

- [x] Full license text is present in `LICENSE` (**Apache-2.0**, decided
      2026-06-21). Chosen for an embeddable building-block library: permissive
      reuse across GPL/MPL/proprietary research infrastructure + an explicit patent
      grant for identity code. `NOTICE` records the upstream-licensed scaffolds
      (Redmine, AuthHelmholtzAAI) that are NOT covered by Apache-2.0.
- [x] `DISCLAIMER.md` clearly states non-affiliation.
- [x] `bash validate.sh` passes from a clean checkout.
- [x] No secrets, client IDs, tenant IDs, screenshots, or private endpoints.
- [x] At least one connector lane has materialized code beyond a README.
- [x] Every public claim distinguishes tested common code from untested connector
      scaffolds.
- [x] README avoids implying official HIFIS/Helmholtz endorsement.
- [x] Source-corpus references are high-level and do not expose private local
      notes. Internal source-corpus identifiers and build-artifact paths are
      generalized to neutral provenance wording in the published tree.
- [x] `SECURITY.md` present with a private disclosure path.
- [x] Federation-trust alignment documented (AARC-G069 conformance, REFEDS R&S
      attribute mapping, Sirtfi posture, REFEDS CoCo 2.0 data minimisation) —
      `docs/FEDERATION_TRUST_ALIGNMENT.md`.
- [x] `CITATION.cff` present (FAIR4RS citability).

## Remaining Before Publish

- [x] License chosen (Apache-2.0) + `LICENSE` + `NOTICE` added + SPDX headers
      applied to all original `src/`/`tests/` Python + `license` set in
      `pyproject.toml` and `CITATION.cff`.
- [x] Operator publish checklist exists:
      `docs/PUBLISH_OPERATOR_CHECKLIST.md`.
- [ ] Zenodo DOI minted from the first tagged release (requires the public repo +
      a release; add the `doi:` to `CITATION.cff` afterwards).
- [ ] (Optional) Full REUSE compliance — per-file SPDX on docs/JSON/YAML, not just
      Python — if a REUSE/Scorecard badge is pursued.

## Nice-To-Have Gates

- [ ] Redmine plugin tree extracted from the source corpus and syntax checked.
- [ ] JupyterHub helper package includes a documented OAuthenticator callback
      pattern.
- [x] CI workflow added for pytest and static checks (`.github/workflows/ci.yml`;
      activates on publish to a forge that runs Actions).
- [x] Example claims fixture included with synthetic identifiers only (AARC-G069
      conformance fixtures use verbatim public reference URNs; connector tests use
      synthetic Helmholtz identifiers).
- [ ] OpenSSF Scorecard workflow enabled (requires the public GitHub repo).
- [ ] OpenSSF Best Practices badge (passing tier) pursued after publish.
