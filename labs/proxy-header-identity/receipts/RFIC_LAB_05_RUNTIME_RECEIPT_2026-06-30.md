# RFIC-LAB-05 Runtime Receipt — 2026-06-30

STATE: HISTORICAL (proves the v0.7.1 versions named here; superseded by labs/RUNTIME_RECEIPT_v0.8.0_2026-12-17.md)
SCOPE: Reusable reverse-proxy identity-header lab — proof record.

## Proof state

| Layer | State | Evidence |
|---|---|---|
| `proxy_identity` helper (claims → safe headers, anti-spoof, fail-closed) | `offline_helper_tested` (DEMONSTRATED) | `tests/test_proxy_identity.py` (8 tests) in the core `validate.sh` suite (240 passed) |
| Reverse-proxy pattern end-to-end (gateway + neutral echo) | `local_runtime_tested` (DEMONSTRATED) | clean-volume `docker compose up --build` → `smoke.py --json` → `ok=true`, all 11 checks true |

Verified from clean volumes (two tiny stdlib Python containers, gateway + echo).

## What is proven — the six requirements

A request authenticated as a synthetic persona, carrying **spoofed** inbound
identity headers, reaches the upstream echo via the gateway; the gateway also
rejects a persona with no durable subject:

| # | Requirement | Runtime evidence |
|---|---|---|
| 1 | durable subject → stable user header | `X-Rfic-User == alice@login.example.org` (the durable subject, not the mutable username) |
| 2 | email / display name / groups / entitlements map deterministically | `X-Rfic-Email`, `X-Rfic-Display-Name`, `X-Rfic-Groups`, `X-Rfic-Entitlements` all present and stable |
| 3 | spoofed inbound identity headers stripped | client `X-Rfic-User: attacker@evil.example` + `X-Rfic-Groups: fed-admins` never reach the upstream; `attacker@evil.example` absent from the echoed headers; legitimate `X-Forwarded-For` survives |
| 4 | missing durable subject fails closed | `ghost` persona (no subject) → gateway returns **HTTP 403**, no forward |
| 5 | AARC-G069 group entitlement → application group | `…:group:project:team#…` → `X-Rfic-Groups: project-team` (`role=admin` → `project_admin`) |
| 6 | no passwords/tokens/session cookies persisted by RFIC | the emitted header set is exactly the identity headers; no `password`/`token`/`cookie`/`authorization` material present |

## Design

- The gateway uses `research_federation_iam.proxy_identity`:
  `strip_spoofed_identity_headers` removes any client-asserted managed identity
  header (case-insensitive); `build_identity_headers` computes the trusted headers
  and raises `MissingRequiredClaim` (→ 403) when no durable subject exists.
- The upstream is a neutral stdlib echo app that reflects received headers as
  JSON. It is deliberately **not** Posit, Shiny, or Jupyter — the lab proves the
  pattern, and no product compatibility is claimed.
- The "authenticated" identity is selected per request by the non-identity
  control header `X-Lab-Persona`, standing in for the proxy's real authenticator.

## Reproduce

```bash
cd labs/proxy-header-identity
docker compose up -d --build
python3 smoke.py --json      # ok=true, proof_state=local_runtime_tested
docker compose down -v
```

Deterministic (no Docker): `python3 smoke.py --self-test --json`;
`python3 -m pytest tests/test_proxy_identity.py tests/test_lab05_proxy_header.py -q`.

## Non-claims

- No production support for any product; no Posit/Shiny/Jupyter compatibility.
- No real IdP, tenant, institution, user, or service data (synthetic personas).
- The gateway performs no authentication of its own; it maps already-established
  claims into headers, which is the reverse-proxy identity pattern.
- No password, token, or session cookie is generated, forwarded, or persisted.
