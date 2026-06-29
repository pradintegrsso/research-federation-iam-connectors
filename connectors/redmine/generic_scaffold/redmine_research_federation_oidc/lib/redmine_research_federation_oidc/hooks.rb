# frozen_string_literal: true

module RedmineResearchFederationOidc
  # View hooks that add the federation login control to the standard Redmine
  # sign-in page. The login control is rendered as a POST form (see the
  # partial), never as a plain link or server-side redirect into /auth/.
  class Hooks < Redmine::Hook::ViewListener
    render_on :view_account_login_bottom,
              partial: 'hooks/research_federation_oidc_login_button'

    render_on :view_layouts_base_html_head,
              partial: 'hooks/research_federation_oidc_head'
  end
end
