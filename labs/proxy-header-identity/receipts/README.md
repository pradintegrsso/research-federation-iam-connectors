# RFIC-LAB-05 Receipts

Runtime receipts record exactly what a local proxy-header identity run proved.
The machine-readable run output (`*.runtime.json`) is git-ignored; the dated
`.md` receipt is the committed, human-readable record. A receipt is written only
after an actual run; `local_runtime_tested` requires the gateway to strip spoofed
inbound headers, inject trusted headers reaching the echo upstream, and fail
closed on a missing durable subject.

The newest run of every lab is in
[`labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md`](../../RUNTIME_RECEIPT_v0.8.0_2026-12-17.md).
