# frozen_string_literal: true

require 'base64'
require 'digest'
require 'json'
require 'net/http'
require 'securerandom'
require 'uri'
require 'jwt'
require_relative 'redmine_research_federation_oidc/hooks'
require_relative 'redmine_research_federation_oidc/group_sync'

module RedmineResearchFederationOidc
  # Logical provider name. Used in routes and the login form action.
  PROVIDER_NAME = :research_federation
  SESSION_STATE_KEY = 'research_federation_oidc_state'
  SESSION_NONCE_KEY = 'research_federation_oidc_nonce'
  SESSION_VERIFIER_KEY = 'research_federation_oidc_code_verifier'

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

  def self.enabled?
    truthy_setting?('enabled') || truthy_env?('RESEARCH_FEDERATION_ENABLED')
  end

  def self.client_id
    ENV.fetch('RESEARCH_FEDERATION_CLIENT_ID', '').to_s.strip
  end

  def self.client_secret
    ENV.fetch('RESEARCH_FEDERATION_CLIENT_SECRET', '').to_s
  end

  def self.redirect_uri
    ENV.fetch('RESEARCH_FEDERATION_REDIRECT_URI', '').to_s.strip
  end

  def self.authorization_url(session)
    require_client_config!

    state = SecureRandom.urlsafe_base64(32)
    nonce = SecureRandom.urlsafe_base64(32)
    verifier = SecureRandom.urlsafe_base64(64)
    challenge = Base64.urlsafe_encode64(
      Digest::SHA256.digest(verifier),
      padding: false
    )

    session[SESSION_STATE_KEY] = state
    session[SESSION_NONCE_KEY] = nonce
    session[SESSION_VERIFIER_KEY] = verifier

    endpoint = URI(discovery.fetch('authorization_endpoint'))
    params = {
      client_id: client_id,
      redirect_uri: redirect_uri,
      response_type: 'code',
      scope: 'openid email profile',
      state: state,
      nonce: nonce,
      code_challenge: challenge,
      code_challenge_method: 'S256'
    }
    endpoint.query = URI.encode_www_form(params)
    endpoint.to_s
  end

  def self.claims_from_callback(params, session)
    require_client_config!

    code = params[:code].to_s
    raise 'missing authorization code' if code.empty?

    validate_state!(params[:state].to_s, session.delete(SESSION_STATE_KEY).to_s)
    nonce = session.delete(SESSION_NONCE_KEY).to_s
    verifier = session.delete(SESSION_VERIFIER_KEY).to_s
    raise 'missing PKCE verifier' if verifier.empty?

    token = exchange_code(code, verifier)
    id_claims = verify_id_token(token.fetch('id_token'), nonce)
    userinfo_claims = userinfo(token.fetch('access_token'))

    # UserInfo wins for federation-specific attributes such as
    # eduPersonEntitlement; ID-token claims still carry issuer/audience proof.
    id_claims.merge(userinfo_claims)
  end

  def self.truthy_env?(key)
    %w[1 true yes on].include?(ENV.fetch(key, '').to_s.strip.downcase)
  end

  def self.truthy_setting?(key)
    value = plugin_setting(key)
    value == true || %w[1 true yes on].include?(value.to_s.strip.downcase)
  end

  def self.plugin_setting(key)
    Setting.plugin_redmine_research_federation_oidc[key]
  rescue StandardError
    nil
  end

  def self.discovery
    config = http_json(URI("#{issuer}/.well-known/openid-configuration"))
    discovered_issuer = config.fetch('issuer')
    raise "issuer mismatch: #{discovered_issuer}" unless discovered_issuer == issuer

    config
  end

  def self.require_client_config!
    raise 'plugin disabled' unless enabled?
    raise 'missing issuer' if issuer.empty?
    raise 'missing client id' if client_id.empty?
    raise 'missing redirect uri' if redirect_uri.empty?
  end

  def self.validate_state!(returned_state, expected_state)
    raise 'missing OIDC state' if returned_state.empty? || expected_state.empty?
    raise 'invalid OIDC state' unless returned_state.bytesize == expected_state.bytesize
    raise 'invalid OIDC state' unless ActiveSupport::SecurityUtils.secure_compare(
      returned_state,
      expected_state
    )
  end

  def self.exchange_code(code, verifier)
    endpoint = URI(discovery.fetch('token_endpoint'))
    request = Net::HTTP::Post.new(endpoint)
    request.basic_auth(client_id, client_secret) unless client_secret.empty?
    request['Content-Type'] = 'application/x-www-form-urlencoded'
    request.body = URI.encode_www_form(
      grant_type: 'authorization_code',
      code: code,
      redirect_uri: redirect_uri,
      code_verifier: verifier
    )
    http_json_request(endpoint, request)
  end

  def self.userinfo(access_token)
    endpoint = URI(discovery.fetch('userinfo_endpoint'))
    request = Net::HTTP::Get.new(endpoint)
    request['Authorization'] = "Bearer #{access_token}"
    http_json_request(endpoint, request)
  end

  def self.verify_id_token(id_token, expected_nonce)
    jwks = JWT::JWK::Set.new(http_json(URI(discovery.fetch('jwks_uri'))).fetch('keys'))
    claims, _headers = JWT.decode(
      id_token,
      nil,
      true,
      algorithms: ['RS256'],
      jwks: jwks,
      aud: client_id,
      verify_aud: true,
      iss: issuer,
      verify_iss: true
    )
    raise 'invalid OIDC nonce' unless claims['nonce'] == expected_nonce

    claims
  end

  def self.http_json(uri)
    request = Net::HTTP::Get.new(uri)
    http_json_request(uri, request)
  end

  def self.http_json_request(uri, request)
    response = Net::HTTP.start(
      uri.hostname,
      uri.port,
      use_ssl: uri.scheme == 'https'
    ) { |http| http.request(request) }
    raise "OIDC endpoint returned #{response.code}" unless response.is_a?(Net::HTTPSuccess)

    JSON.parse(response.body)
  end
end
