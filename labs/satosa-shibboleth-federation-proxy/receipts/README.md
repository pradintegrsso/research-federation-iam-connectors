# RFIC-LAB-06b Receipts

Runtime receipts record exactly what a local Shibboleth-IdP-to-SATOSA
federation-proxy run proved and what remained unproven. The machine-readable
run output (`*.runtime.json`) is git-ignored; the dated `.md` receipt is the
committed, human-readable record.

A receipt is only written after an actual run. It must state the exact
reproduce commands, the pinned Shibboleth IdP + Jetty versions, the pinned
SATOSA image digest, the attribute mediation table, the proof state, and the
non-claims (ROADMAP `local_runtime_tested` requires third-party
reproducibility, not a one-off run).

The newest run of every lab is in
[`labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md`](../../RUNTIME_RECEIPT_v0.8.0_2026-12-17.md).
