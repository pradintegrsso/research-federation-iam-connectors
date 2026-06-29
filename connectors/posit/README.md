# Posit / RStudio Connector Lane

Status: `proxy_header_helper_offline_tested`

This lane covers Posit Workbench identity integration patterns where an
upstream component authenticates the user and forwards an application-facing
username and, optionally, group headers.

Implemented helper:

- `research_federation_iam.posit_proxy.workbench_proxy_config`
- `research_federation_iam.posit_proxy.build_proxy_headers`
- `research_federation_iam.posit_proxy.render_workbench_rserver_conf`

The helper maps normalized federation claims into proxied-auth headers and
renders the relevant `rserver.conf` lines for review.

Official-doc alignment:

- Posit Workbench supports proxied authentication through configurable user and
  group headers.
- This lane keeps the authenticating proxy boundary explicit: the helper maps
  already-authenticated upstream claims; it does not authenticate users itself.

Proof boundary:

- Offline unit-tested helper only.
- No Posit Workbench runtime validation.
- No live reverse-proxy configuration validation.
