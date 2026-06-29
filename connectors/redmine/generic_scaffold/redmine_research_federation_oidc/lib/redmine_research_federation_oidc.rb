# frozen_string_literal: true

require_relative 'redmine_research_federation_oidc/hooks'
require_relative 'redmine_research_federation_oidc/group_sync'

module RedmineResearchFederationOidc
  # Logical OmniAuth strategy name. Used in routes and the login form action.
  PROVIDER_NAME = :research_federation

  # The issuer is required and has no built-in default. It is read from the
  # plugin settings first, then from an environment variable, so deployment
  # secrets and endpoints stay out of source control.
  #
  # EXAMPLE ONLY (replace with your federation's issuer):
  #   https://login.example-federation.org/oauth2/
  def self.issuer
    from_setting = begin
      Setting.plugin_redmine_research_federation_oidc['issuer'].to_s.strip
    rescue StandardError
      ''
    end
    return from_setting unless from_setting.empty?

    ENV.fetch('RESEARCH_FEDERATION_ISSUER', '')
  end
end

# Register the OIDC provider with OmniAuth. The middleware MUST be inserted
# after Rails session middleware so that state/nonce round-trips have a session
# to bind to.
Rails.application.config.middleware.use OmniAuth::Builder do
  provider :openid_connect, {
    name: RedmineResearchFederationOidc::PROVIDER_NAME,
    issuer: RedmineResearchFederationOidc.issuer,
    # Endpoints are resolved from the issuer's discovery document; do not pin
    # authorize/token/userinfo URLs by hand unless discovery is unavailable.
    discovery: true,
    scope: %i[openid email profile],
    response_type: :code,
    uid_field: 'sub',
    pkce: true,
    send_nonce: true,
    send_state: true,
    require_state: true,
    client_auth_method: :basic,
    client_options: {
      identifier: ENV.fetch('RESEARCH_FEDERATION_CLIENT_ID', ''),
      secret: ENV.fetch('RESEARCH_FEDERATION_CLIENT_SECRET', ''),
      redirect_uri: ENV.fetch('RESEARCH_FEDERATION_REDIRECT_URI', '')
    }
  }
end

OmniAuth.config.logger = Rails.logger
# Request phase must be POST-only to avoid the CVE-2015-9284 login CSRF class.
OmniAuth.config.allowed_request_methods = [:post]
OmniAuth.config.silence_get_warning = false
