# RFIC-LAB-04 Receipts

Runtime receipts record exactly what a local LimeSurvey admin-identity run proved
and what remained unproven. The machine-readable run output (`*.runtime.json`) is
git-ignored; the dated `.md` receipt is the committed, human-readable record.

A receipt is written only after an actual run and grades the proof state honestly
(`local_runtime_tested` requires the RFIC identity record to be imported into a
real LimeSurvey and verified in its database). The survey-response boundary and
no-password-transport invariants are asserted every run.

The newest run of every lab is in
[`labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md`](../../RUNTIME_RECEIPT_v0.8.0_2026-12-17.md).
