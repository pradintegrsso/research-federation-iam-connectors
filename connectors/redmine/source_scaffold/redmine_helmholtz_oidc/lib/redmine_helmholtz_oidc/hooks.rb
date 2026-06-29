# frozen_string_literal: true

module RedmineHelmholtzOidc
  class Hooks < Redmine::Hook::ViewListener
    # Inject OIDC login button below standard login form
    # MP04/FP15: POST form with CSRF token — NEVER a link or server redirect
    render_on :view_account_login_bottom,
              partial: 'hooks/helmholtz_oidc_login_button'

    # Inject minimal CSS for the login button
    render_on :view_layouts_base_html_head,
              partial: 'hooks/helmholtz_oidc_head'
  end
end
