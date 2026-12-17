# RFIC-LAB-05 — Reusable Reverse-Proxy Identity Lab

Proves the generic reverse-proxy identity-header pattern: an authenticating proxy
injects trusted identity headers (derived from federation claims) into an
upstream request, while stripping any spoofed identity headers a client tries to
assert. This is the cross-cutting pattern for services that lack a native
federation client (Posit Workbench, Shiny Server, Jupyter-style apps, internal
tools) — but the lab claims **no compatibility with any specific product**: the
upstream is a neutral echo app.

Opt-in and **firewalled from the deterministic core** (ROADMAP Principle 6):
`bash validate.sh` never builds or runs this lab.

## Topology

| Component | Role |
|---|---|
| `gateway/` | identity gateway using `research_federation_iam.proxy_identity`: strips spoofed inbound identity headers, injects trusted ones, fails closed |
| `echo/` | neutral upstream that reflects the headers it received as JSON (NOT Posit/Shiny/Jupyter) |

The "authenticated" identity is selected per request by the non-identity control
header `X-Lab-Persona`, standing in for whatever the proxy's real authenticator
(OIDC/SAML/upstream-proxy) would have established.

## What it proves (the six requirements)

1. **Durable subject → stable user header** — `X-Rfic-User` carries the durable
   federation subject, not a mutable username.
2. **Deterministic mapping** — email, display name, groups, and entitlements map
   to fixed headers; same claims → same headers.
3. **Spoof stripping** — a client sending `X-Rfic-User: attacker` /
   `X-Rfic-Groups: fed-admins` reaches the upstream with the *trusted* values, not
   the spoofed ones; legitimate headers (e.g. `X-Forwarded-For`) survive.
4. **Fail closed** — a persona with no durable subject is rejected (HTTP 403); no
   unidentified request is forwarded.
5. **AARC-G069 group → application group header** — `…:group:project:team#…`
   becomes `X-Rfic-Groups: project-team` (role preserved for `role=admin`).
6. **No secret material** — the trusted header set carries no password, token, or
   session cookie; RFIC persists none.

## Run it

Deterministic (no Docker — part of `validate.sh`):

```bash
python3 labs/proxy-header-identity/smoke.py --self-test --json
python3 -m pytest tests/test_proxy_identity.py tests/test_lab05_proxy_header.py -q
```

Runtime (Docker), from the lab directory:

```bash
cd labs/proxy-header-identity
docker compose up -d --build --wait
python3 smoke.py --json      # expect ok=true, proof_state=local_runtime_tested
docker compose down -v
```

## Non-claims

- No production support for any product; no Posit/Shiny/Jupyter compatibility is
  claimed — the upstream is a neutral echo app.
- No real IdP, tenant, institution, user, or service data.
- The gateway performs no authentication of its own (the persona is synthetic);
  it maps already-established claims into headers, which is the proxy pattern.
- No password, token, or session cookie is generated, forwarded, or persisted by
  RFIC.
