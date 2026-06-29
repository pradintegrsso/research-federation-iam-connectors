# Security Policy

This repository is an unofficial, offline helper library for research-federation
IAM patterns (see [DISCLAIMER.md](DISCLAIMER.md)). It ships no running service and
holds no secrets, credentials, or tenant data. Even so, identity and access code
warrants a clear disclosure path.

## Reporting a vulnerability

**Do not open a public issue for a suspected vulnerability.**

Report privately to the maintainer. Until a public security contact is published
with the first external release, route reports through the repository owner's
private contact channel and mark the subject line `SECURITY`.

Please include:

- the file and function involved,
- a description of the issue and its impact,
- a minimal reproduction or proof-of-concept where possible.

You can expect an acknowledgement and an initial assessment; fixes for confirmed
issues are prioritised over feature work.

## Scope

In scope:

- entitlement / claim parsing logic (`src/research_federation_iam/`),
- connector helper logic that maps federation claims to target-system access
  plans,
- anything that could cause a helper to over-grant, mis-map an entitlement, or
  leak a claim it should not.

Out of scope (by design — these surfaces are not implemented here):

- runtime authentication flows, token validation, or session handling,
- any live OIDC/SAML/LDAP exchange,
- target-system data-plane access,
- vulnerabilities in the upstream products this repo only *source-maps*
  (SENAITE, Baobab, OpenELIS, iSkyLIMS, LimeSurvey, Redmine, JupyterHub, etc.) —
  report those to their respective projects.

## For deployers

These helpers are building blocks, not a hardened product. A deployment that
embeds them is responsible for its own:

- security incident response posture (see Sirtfi alignment in
  [`docs/FEDERATION_TRUST_ALIGNMENT.md`](docs/FEDERATION_TRUST_ALIGNMENT.md)),
- token validation and transport security,
- data-protection review (REFEDS Code of Conduct 2.0),
- dependency and supply-chain hygiene.

This file is a disclosure policy, **not** a security certification.
