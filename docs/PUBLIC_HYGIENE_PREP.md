# Public Hygiene Prep

STATE: PREPARED (docs + inert template only — no live action taken)
DATE: 2026-07-02
SCOPE: Enumerate the remaining public-repository hygiene items from
`docs/SHAREABILITY_THRESHOLD.md` ("Nice-To-Have Gates" / OpenSSF items) and
describe exactly what an operator would need to do to close each one. This
file does not close any of them itself.

## Why this file exists

`docs/SHAREABILITY_THRESHOLD.md` already tracks two OpenSSF-related items as
unchecked:

```
- [ ] OpenSSF Scorecard workflow enabled (requires the public GitHub repo).
- [ ] OpenSSF Best Practices badge (passing tier) pursued after publish.
```

Both require actions against the live public GitHub repository (enabling a
workflow run, applying for and passing a badge assessment) that this
preparation pass is explicitly not authorized to perform. This document is
the readiness surface: it names what exists today, what a Scorecard workflow
would need, and what stays with the operator.

## What this prep pass does and does not do

**Does:**
- Documents current repository hygiene state as observed in this source tree.
- Provides an inert Scorecard workflow template (`.github/workflows/scorecard.yml.template`)
  the operator can review and rename to activate later.
- Enumerates every action that remains operator-gated, with the exact command
  or click each one requires.

**Does not:**
- Modify GitHub repository settings (branch protection, Actions permissions,
  security policy toggles, etc.).
- Add or claim any badge (OpenSSF Best Practices, Scorecard score, or
  otherwise) that has not actually run and passed on the public repository.
- Enable or trigger any live GitHub Actions workflow beyond the existing,
  unmodified `.github/workflows/ci.yml`.
- Tag, release, or otherwise mutate the public GitHub repository or the
  Zenodo record.
- Weaken `tools/check_no_sovereign.sh` or any publish-gate mechanism.

## Current state (observed, not asserted)

| Surface | State |
|---|---|
| `LICENSE` | Apache-2.0, present |
| `NOTICE` | present, documents upstream-licensed scaffolds |
| `DISCLAIMER.md` | present, non-affiliation statement |
| `SECURITY.md` | present, private disclosure path |
| `CITATION.cff` | present, FAIR4RS shape, concept DOI `10.5281/zenodo.21062249` minted |
| `.github/workflows/ci.yml` | present, runs `bash validate.sh` on push/PR/dispatch to `main`; uses `actions/checkout@v4` + `actions/setup-python@v5`; **no `permissions:` block today** |
| Local test suite | 314 tests passing per `docs/SHAREABILITY_THRESHOLD.md` / prior release receipts |
| `docs/FEDERATION_TRUST_ALIGNMENT.md` | present, AARC-G069 / REFEDS R&S / Sirtfi / REFEDS CoCo 2.0 documented |
| OpenSSF Scorecard workflow | **not present, not enabled** — only the inert template added by this pass |
| OpenSSF Best Practices badge | **not pursued, not claimed** |

Nothing above is a compliance claim. It is a description of what already
exists in the source tree at the time this prep was authored.

## Documented recommendation (NOT applied in this chain): `ci.yml` `permissions:` block

`.github/workflows/ci.yml` currently has no `permissions:` block. Under
GitHub Actions' default token permissions, workflow-issued `GITHUB_TOKEN`
credentials can receive broader-than-necessary scope depending on the
repository's org/account-level default. The commonly recommended hardening
is a workflow-level least-privilege declaration such as:

```yaml
permissions:
  contents: read
```

This is a **documented recommendation only**. Per this chain's hard
non-negotiables, `.github/workflows/ci.yml` is not modified here. If the
operator wants this applied, it is a one-line addition to the existing
workflow file, made directly by the operator (or by a future chain the
operator explicitly authorizes to touch `ci.yml`).

## OpenSSF Scorecard — what it is and what activating it requires

[OpenSSF Scorecard](https://github.com/ossf/scorecard) is an automated tool
that scores a public GitHub repository against a fixed checklist of supply-
chain security practices (branch protection, signed releases, dependency
pinning, SAST usage, vulnerability disclosure, etc.) and publishes a numeric
score (0–10) and a badge.

**What exists today**: `.github/workflows/scorecard.yml.template` — an inert
template of the standard `ossf/scorecard-action` workflow, added by this
prep pass. It uses the `.template` suffix specifically so that **GitHub
Actions does not discover or run it**: GitHub only scans
`.github/workflows/*.yml` and `.github/workflows/*.yaml`; a `.yml.template`
file is inert by construction until an operator renames it.

**What activating it would require (all operator-gated):**

1. Rename `.github/workflows/scorecard.yml.template` to
   `.github/workflows/scorecard.yml` in a commit against the public repo (or
   the sovereign source tree, batched through the normal publish flow below).
2. On the public GitHub repository settings: enable "Dependency graph" if not
   already on (Scorecard's dependency-pinning checks depend on it).
3. Decide on a results-publishing mode:
   - **Public results repo mode** (recommended by the upstream project for
     open-source repos): results publish to the OpenSSF public dataset and a
     badge becomes available. Requires no additional secret for public repos
     using `token: ${{ secrets.GITHUB_TOKEN }}` in the standard template.
   - **Private/local-only mode**: results stay in the repo's own Actions run
     logs only; no badge.
4. First run happens on the next matching trigger (the standard template
   triggers on a schedule plus `branch_protection_rule` and `push` to the
   default branch). The operator should let this run at least once and
   **review the actual score** before deciding whether to surface a badge in
   `README.md`.
5. Only after a real, passing (or acceptable) Scorecard run has completed on
   the public repository may a badge be added to `README.md`. Adding a badge
   before a real run exists would violate this chain's hard non-negotiable
   ("Do not add a live badge for any check that has not actually run and
   passed on the public repo") — so this prep pass does not add one.

**This chain performs none of the above.** Steps 1–5 are entirely
operator-gated, listed here so the operator has the full path in one place
instead of researching Scorecard activation from scratch when ready.

## OpenSSF Best Practices badge — what it is and what pursuing it requires

The [OpenSSF Best Practices badge](https://www.bestpractices.dev/) (formerly
CII Best Practices) is a self-assessment questionnaire against a checklist of
open-source project health criteria (documentation, build reproducibility,
testing, security response process, etc.). Unlike Scorecard, it is **not**
automated — a human answers the questionnaire on bestpractices.dev and the
project is scored `in_progress` / `passing` / `silver` / `gold` based on
self-reported (spot-checked) answers.

**What pursuing it would require (all operator-gated):**

1. Operator creates a project entry on bestpractices.dev pointing at the
   public GitHub repository.
2. Operator (not this chain) answers the questionnaire truthfully against
   the actual state of the repository.
3. Badge tier is whatever the honest answers produce — this chain makes no
   claim about what tier the project would achieve, and does not pre-fill or
   suggest answers to the questionnaire.
4. Only after the badge exists on bestpractices.dev with a real tier may a
   README badge link be added, and only reflecting the actual tier reached.

**This chain performs none of the above and makes no claim about the
project's Best Practices tier.**

## Summary table — operator-gated actions

| # | Action | Where | Gate type |
|---|---|---|---|
| 1 | Apply `permissions: contents: read` to `.github/workflows/ci.yml` | source repo commit | doc recommendation only, not applied here |
| 2 | Rename `scorecard.yml.template` → `scorecard.yml` | source repo commit (batched publish) | operator commit |
| 3 | Enable "Dependency graph" on public repo settings | GitHub repo settings | GitHub UI, operator hands |
| 4 | Let Scorecard run once on public repo, review real score | GitHub Actions | live workflow run, operator observes |
| 5 | Add Scorecard badge to `README.md` — only after step 4 produces a real result | source repo commit | operator commit, evidence-gated |
| 6 | Create bestpractices.dev project entry | external site | operator account action |
| 7 | Answer Best Practices questionnaire | external site | operator, truthful self-report |
| 8 | Add Best Practices badge to `README.md` — only after step 7 produces a real tier | source repo commit | operator commit, evidence-gated |

None of items 1–8 are performed by this prep pass.

## Non-Claims

- No GitHub repository setting is enabled, disabled, or modified by this
  prep pass.
- No badge (Scorecard, Best Practices, or any other) is added to `README.md`
  or any published surface by this prep pass.
- No claim of OpenSSF Best Practices compliance, passing tier, or any
  specific Scorecard numeric score is made anywhere in this document or in
  the accompanying template.
- The Scorecard workflow template is inert (`.template` suffix) and will not
  execute on GitHub Actions until an operator explicitly renames it.
- `.github/workflows/ci.yml` is unmodified by this prep pass; the
  `permissions:` hardening above is a documented recommendation only.
- This prep pass does not push, tag, release, or otherwise mutate the public
  GitHub repository or the Zenodo record.
