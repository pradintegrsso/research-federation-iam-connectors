# JupyterHub Optional Runtime

The JupyterHub lane has two layers:

1. **Pure helper layer** — installed with the base package, tested offline, and
   dependency-free.
2. **Optional runtime layer** — installs JupyterHub and OAuthenticator so the
   `ResearchFederationOAuthenticator` subclass can be imported in a real
   JupyterHub environment.

Install the optional runtime dependencies only when deploying into a JupyterHub
environment:

```bash
python3 -m pip install "research-federation-iam-connectors[jupyterhub]"
```

For local development from this checkout:

```bash
python3 -m pip install -e ".[dev,jupyterhub]"
```

## Configuration Shape

The helper follows the current OAuthenticator pattern:

- `manage_groups = True`
- `auth_state_groups_key` may be a callable
- `allowed_groups` should be explicit unless `allow_all` is deliberately chosen

Example:

```python
from research_federation_iam.jupyterhub import groups_from_auth_state

c.JupyterHub.authenticator_class = (
    "research_federation_iam.jupyterhub.ResearchFederationOAuthenticator"
)
c.ResearchFederationOAuthenticator.manage_groups = True
c.ResearchFederationOAuthenticator.auth_state_groups_key = groups_from_auth_state
c.ResearchFederationOAuthenticator.allowed_groups = {"fed-project/team"}
```

## Boundary

This repo still does **not** claim:

- live JupyterHub deployment validation;
- live OIDC/OAuth flow validation;
- client secret handling;
- notebook server or user data-plane handling;
- official HIFIS, Helmholtz, DFN, eduGAIN, JupyterHub, or OAuthenticator
  endorsement.

The optional extra is a packaging affordance, not a proof-rung promotion.

