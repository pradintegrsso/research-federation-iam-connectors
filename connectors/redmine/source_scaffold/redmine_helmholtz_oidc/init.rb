# frozen_string_literal: true

require File.expand_path('lib/redmine_helmholtz_oidc', __dir__)

Redmine::Plugin.register :redmine_helmholtz_oidc do
  name 'Redmine Helmholtz AAI OIDC'
  author 'HIFIS Community'
  description 'OpenID Connect authentication via Helmholtz AAI (HIFIS) with JIT provisioning and VO group mapping.'
  version '1.0.0'
  url 'https://github.com/hifis-net/redmine_helmholtz_oidc'
  author_url 'https://hifis.net'

  requires_redmine version_or_higher: '6.0.0'

  settings default: {
    'enabled' => false,
    'auto_registration' => true,
    'allowed_domains' => '',
    'managed_group_prefix' => 'hifis-',
    'sync_groups' => true
  }, partial: 'settings/redmine_helmholtz_oidc_settings'
end
