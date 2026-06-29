# frozen_string_literal: true

require_relative 'redmine_helmholtz_oidc/hooks'
require_relative 'redmine_helmholtz_oidc/group_sync'

# OmniAuth middleware registration — AFTER session middleware (invariant from RESEARCH_06 Δ.1.3)
Rails.application.config.middleware.use OmniAuth::Builder do
  provider :openid_connect, {
    name: :helmholtz_aai,
    issuer: ENV.fetch('HELMHOLTZ_ISSUER', 'https://login.helmholtz.de/oauth2/'),
    discovery: true, # MP11: discovery is authoritative for endpoints
    scope: %i[openid email profile eduperson_entitlement voperson_id],
    response_type: :code,
    uid_field: 'sub',
    pkce: true,                  # SEC06
    send_nonce: true,            # SEC03
    send_state: true,            # SEC02
    require_state: true,         # SEC02
    client_auth_method: :basic,
    client_options: {
      identifier: ENV.fetch('HELMHOLTZ_CLIENT_ID', ''),
      secret: ENV.fetch('HELMHOLTZ_CLIENT_SECRET', ''),
      redirect_uri: ENV.fetch('HELMHOLTZ_REDIRECT_URI', '')
      # host/scheme/port intentionally omitted — discovery: true
      # resolves endpoints from issuer (MP11). Override only if discovery
      # metadata is known-bad (document why).
    }
  }
end

# OmniAuth configuration
OmniAuth.config.logger = Rails.logger
OmniAuth.config.allowed_request_methods = [:post] # SEC01: POST-only, CVE-2015-9284
OmniAuth.config.silence_get_warning = false        # Loud failure on GET attempts
