# frozen_string_literal: true

require File.expand_path('lib/redmine_research_federation_oidc', __dir__)

Redmine::Plugin.register :redmine_research_federation_oidc do
  name 'Redmine Research Federation OIDC'
  author 'Research Federation IAM Connectors contributors'
  description 'Neutral OpenID Connect login for Redmine against a research ' \
              'identity federation, with optional just-in-time provisioning ' \
              'and AARC-G069 entitlement to group synchronization.'
  version '0.1.0'
  url 'https://example.org/research-federation-iam-connectors'
  author_url 'https://example.org/research-federation-iam-connectors'

  requires_redmine version_or_higher: '6.0.0'

  # All federation-specific values are operator-configured settings. There is
  # no provider baked in as the only option; `issuer` and `client_*` are
  # supplied at deploy time, and `entitlement_namespace` defaults to a neutral
  # placeholder that the operator must replace with their federation namespace.
  settings default: {
    'enabled' => false,
    'issuer' => '',
    'auto_registration' => false,
    'allowed_domains' => '',
    'sync_groups' => true,
    'entitlement_namespace' => 'example.org',
    'managed_group_prefix' => 'fed-'
  }, partial: 'settings/redmine_research_federation_oidc_settings'
end
