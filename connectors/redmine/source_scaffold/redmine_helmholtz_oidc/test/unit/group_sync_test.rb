# frozen_string_literal: true

require_relative '../test_helper'

class GroupSyncTest < ActiveSupport::TestCase
  include HelmholtzOidcTestHelper

  def setup
    enable_plugin!
    @user = User.generate!(login: 'synctest', mail: 'synctest@helmholtz.de')
  end

  test 'parses AARC-G069 entitlements into group names' do
    entitlements = [
      'urn:geant:helmholtz.de:group:Helmholtz-member#login.helmholtz.de',
      'urn:geant:helmholtz.de:group:my-project#login.helmholtz.de',
      'urn:geant:helmholtz.de:group:vo:subgroup:team#login.helmholtz.de'
    ]

    RedmineHelmholtzOidc::GroupSync.sync(@user, entitlements)

    group_names = @user.groups.reload.pluck(:lastname)
    assert_includes group_names, 'hifis-Helmholtz-member'
    assert_includes group_names, 'hifis-my-project'
    assert_includes group_names, 'hifis-vo-subgroup-team'
  end

  test 'handles role entitlements' do
    entitlements = [
      'urn:geant:helmholtz.de:group:project-x:role=admin#login.helmholtz.de'
    ]

    RedmineHelmholtzOidc::GroupSync.sync(@user, entitlements)

    group_names = @user.groups.reload.pluck(:lastname)
    assert_includes group_names, 'hifis-project-x_admin'
  end

  test 'removes stale managed groups' do
    # Pre-add a managed group
    old_group = Group.create!(lastname: 'hifis-old-group')
    old_group.users << @user

    # Sync with only new entitlements (old group not present)
    entitlements = ['urn:geant:helmholtz.de:group:new-group#login.helmholtz.de']
    RedmineHelmholtzOidc::GroupSync.sync(@user, entitlements)

    @user.reload
    group_names = @user.groups.pluck(:lastname)
    assert_not_includes group_names, 'hifis-old-group', 'Stale managed group should be removed'
    assert_includes group_names, 'hifis-new-group'
  end

  test 'does not touch non-managed groups' do
    # Pre-add a non-managed group
    manual_group = Group.create!(lastname: 'Manual Team')
    manual_group.users << @user

    entitlements = ['urn:geant:helmholtz.de:group:only-this#login.helmholtz.de']
    RedmineHelmholtzOidc::GroupSync.sync(@user, entitlements)

    @user.reload
    group_names = @user.groups.pluck(:lastname)
    assert_includes group_names, 'Manual Team', 'Non-managed group must be preserved'
  end

  test 'ignores non-helmholtz entitlements' do
    entitlements = [
      'urn:mace:dir:entitlement:common-lib-terms',
      'urn:geant:helmholtz.de:group:valid#login.helmholtz.de'
    ]

    RedmineHelmholtzOidc::GroupSync.sync(@user, entitlements)

    group_names = @user.groups.reload.pluck(:lastname)
    assert_equal 1, group_names.count { |n| n.start_with?('hifis-') }
  end

  test 'handles empty entitlements gracefully' do
    RedmineHelmholtzOidc::GroupSync.sync(@user, [])
    RedmineHelmholtzOidc::GroupSync.sync(@user, nil)
    # No error, no groups added
    assert_equal 0, @user.groups.reload.count
  end

  test 'skips sync when disabled in settings' do
    Setting.plugin_redmine_helmholtz_oidc = Setting.plugin_redmine_helmholtz_oidc.merge(
      'sync_groups' => 'false'
    )

    entitlements = ['urn:geant:helmholtz.de:group:should-not-sync#login.helmholtz.de']
    RedmineHelmholtzOidc::GroupSync.sync(@user, entitlements)

    assert_equal 0, @user.groups.reload.count
  end
end
