# Service Connector Taxonomy

The repo is organized by service-integration shape, not by one named platform.

## Connector Classes

| Class | Examples | IAM problem |
|---|---|---|
| Project/work management | Redmine | JIT users, project groups, managed-group cleanup. |
| Notebook/compute access | JupyterHub, RStudio/Posit | Login admission, group/admin mapping, environment variables. |
| Web application access | R Shiny, ILIAS, LimeSurvey | OIDC login, course/app/survey authorization, group claims. |
| Service management | Efecte | Account linking, requester/agent group mapping. |
| Research tooling | Endnote | License/access eligibility by affiliation or group. |
| Lab systems | LIMS | Strict local authorization overlay after federation login. |
| Survey/research data collection | LimeSurvey | Access separation between survey operators, research teams, and participant-facing flows. |

## Shared Connector Responsibilities

Each connector lane should define:

- supported target versions,
- required OIDC scopes,
- durable subject-key claim,
- JIT provisioning behavior,
- group/role mapping behavior,
- local manual override model,
- managed-vs-unmanaged group boundary,
- absence handling,
- test harness,
- non-affiliation disclaimer.

## Non-Goal

The repo should not turn into a collection of one-off snippets. Each connector
should reuse the common claim contract and only implement target-specific
behavior.
