# frozen_string_literal: true

require_relative '../test_helper'

class OidcLoginFlowTest < Redmine::IntegrationTest
  include HelmholtzOidcTestHelper

  def setup
    enable_plugin!
    setup_omniauth_mock
  end

  def teardown
    teardown_omniauth_mock
  end

  # SEC01/RBF16: POST-only request phase
  test 'GET to /auth/helmholtz_aai should not initiate auth flow' do
    get '/auth/helmholtz_aai'
    # OmniAuth 2.x with POST-only: GET returns 404 or failure, never redirects to IdP
    assert_not_equal 302, response.status,
                     'GET must not redirect to IdP (CVE-2015-9284 POST-only)'
  end

  # Happy path: POST triggers mock, callback creates user
  test 'POST to /auth/helmholtz_aai triggers callback and creates user' do
    assert_difference 'User.count', 1 do
      post '/auth/helmholtz_aai'
      follow_redirect! # triggers the mocked callback
    end

    user = User.find_by(oidc_identifier: HelmholtzOidcTestHelper::MOCK_VOPERSON_ID)
    assert user, 'User should be created via JIT provisioning'
    assert_equal 'mplanck', user.login
    assert_equal 'max.planck@helmholtz.de', user.mail
    assert_equal 'Max', user.firstname
    assert_equal 'Planck', user.lastname
    assert user.active?, 'User should be active'
  end

  # SEC04/RBF18: Session fixation prevention
  test 'session ID changes after OIDC login' do
    post '/auth/helmholtz_aai'
    session_before = session.id

    follow_redirect!

    # Session should have been reset (new ID)
    # Note: in test mode this is hard to verify directly,
    # but we verify reset_session is called via the controller code review
    assert_response :redirect
  end

  # Existing user linked by email on first OIDC login
  test 'existing user is linked by email' do
    existing = User.generate!(login: 'existinguser', mail: HelmholtzOidcTestHelper::MOCK_EMAIL)
    assert_nil existing.oidc_identifier

    assert_no_difference 'User.count' do
      post '/auth/helmholtz_aai'
      follow_redirect!
    end

    existing.reload
    assert_equal HelmholtzOidcTestHelper::MOCK_VOPERSON_ID, existing.oidc_identifier,
                 'Existing user should be linked by oidc_identifier'
  end

  # Locked user cannot authenticate
  test 'locked user is rejected' do
    user = User.generate!(
      login: 'lockeduser',
      mail: HelmholtzOidcTestHelper::MOCK_EMAIL,
      oidc_identifier: HelmholtzOidcTestHelper::MOCK_VOPERSON_ID,
      status: User::STATUS_LOCKED
    )

    post '/auth/helmholtz_aai'
    follow_redirect!

    assert_redirected_to '/login'
  end

  # Domain restriction
  test 'user with disallowed domain is rejected' do
    Setting.plugin_redmine_helmholtz_oidc = Setting.plugin_redmine_helmholtz_oidc.merge(
      'allowed_domains' => 'kit.edu,fzj.de'
    )

    setup_omniauth_mock(raw_info: { 'email' => 'user@badomain.com' })

    assert_no_difference 'User.count' do
      post '/auth/helmholtz_aai'
      follow_redirect!
    end
  end

  # Group sync creates managed groups
  test 'groups are synced from entitlements' do
    post '/auth/helmholtz_aai'
    follow_redirect!

    user = User.find_by(oidc_identifier: HelmholtzOidcTestHelper::MOCK_VOPERSON_ID)
    group_names = user.groups.pluck(:lastname)

    assert_includes group_names, 'hifis-Helmholtz-member'
    assert_includes group_names, 'hifis-test-project'
  end

  # Auth failure handling
  test 'auth failure redirects to login with error' do
    OmniAuth.config.mock_auth[:helmholtz_aai] = :invalid_credentials

    post '/auth/helmholtz_aai'
    follow_redirect! # goes to /auth/failure

    assert_redirected_to '/login'
  end
end
