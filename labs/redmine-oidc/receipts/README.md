# RFIC-LAB-03 Receipts

Runtime receipts record exactly what a local Redmine OIDC run proved and what
remained unproven. The machine-readable run output (`*.runtime.json`) is
git-ignored; the dated `.md` receipt is the committed, human-readable record.

A receipt is written only after an actual run, and grades the proof state
honestly (`plugin_loaded` / `oidc_wired` / `local_runtime_tested`) with the exact
reproduce commands. `local_runtime_tested` requires a full headless
authorization-code login plus verified AARC-G069 group synchronization, not a
one-off maintainer run.
