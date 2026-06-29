# frozen_string_literal: true

require File.expand_path('../../../test/test_helper', __dir__)

# OmniAuth test mode
OmniAuth.config.test_mode = true

module HelmholtzOidcTestHelper
  MOCK_VOPERSON_ID = 'abcdef1234567890@login.helmholtz.de'
  MOCK_EMAIL = 'max.planck@helmholtz.de'

  def setup_omniauth_mock(overrides = {})
    raw_info = {
      'sub' => 'abcdef-1234-5678-90ab-cdef12345678',
      'voperson_id' => MOCK_VOPERSON_ID,
      'email' => MOCK_EMAIL,
      'email_verified' => true,
      'given_name' => 'Max',
      'family_name' => 'Planck',
      'preferred_username' => 'mplanck',
      'eduperson_entitlement' => [
        'urn:geant:helmholtz.de:group:Helmholtz-member#login.helmholtz.de',
        'urn:geant:helmholtz.de:group:test-project#login.helmholtz.de'
      ]
    }.merge(overrides.fetch(:raw_info, {}))

    OmniAuth.config.mock_auth[:helmholtz_aai] = OmniAuth::AuthHash.new(
      provider: 'helmholtz_aai',
      uid: raw_info['sub'],
      info: {
        email: raw_info['email'],
        first_name: raw_info['given_name'],
        last_name: raw_info['family_name']
      },
      credentials: {
        token: 'mock_access_token',
        expires_at: 1.hour.from_now.to_i,
        expires: true
      },
      extra: { raw_info: raw_info }
    )
  end

  def teardown_omniauth_mock
    OmniAuth.config.mock_auth[:helmholtz_aai] = nil
  end

  def enable_plugin!
    Setting.plugin_redmine_helmholtz_oidc = {
      'enabled' => 'true',
      'auto_registration' => 'true',
      'allowed_domains' => '',
      'managed_group_prefix' => 'hifis-',
      'sync_groups' => 'true'
    }
  end
end
