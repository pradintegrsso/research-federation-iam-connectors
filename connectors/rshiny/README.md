# R Shiny Connector Lane

Status: `proxy_header_helper_offline_tested`

This lane covers Shiny Server access patterns where an authenticating proxy
forwards a username header and, optionally, a comma-delimited group header.

Implemented helper:

- `research_federation_iam.posit_proxy.shiny_server_proxy_config`
- `research_federation_iam.posit_proxy.build_proxy_headers`
- `research_federation_iam.posit_proxy.render_shiny_server_auth_proxy`

The helper maps normalized federation claims into headers and renders the
Shiny Server `auth_proxy` directive shape.

Official-doc alignment:

- Shiny Server's `auth_proxy` mode uses a username header and can optionally
  use a group header.
- The groups header is intentionally not emitted unless explicitly configured.

Proof boundary:

- Offline unit-tested helper only.
- No Shiny Server runtime validation.
- No application-level authorization test.
