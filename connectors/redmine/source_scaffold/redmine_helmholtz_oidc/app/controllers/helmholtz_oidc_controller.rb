# frozen_string_literal: true

class HelmholtzOidcController < ApplicationController
  skip_before_action :check_if_login_required

  # OmniAuth callback — IdP redirects here after successful authentication
  def callback
    auth = request.env['omniauth.auth']
    unless auth
      flash[:error] = l(:error_helmholtz_oidc_no_auth_data)
      redirect_to signin_path
      return
    end

    claims = auth.extra.raw_info

    # Lookup chain: oidc_identifier → email → JIT provision
    user = find_or_provision_user(auth, claims)

    unless user
      flash[:error] = l(:error_helmholtz_oidc_provision_failed)
      redirect_to signin_path
      return
    end

    # Group sync from entitlements
    entitlements = Array(claims['eduperson_entitlement'] || claims['entitlements'])
    RedmineHelmholtzOidc::GroupSync.sync(user, entitlements)

    if user.active?
      # SEC04: Session fixation prevention — reset AFTER extracting auth data
      return_to = session[:return_to]
      reset_session
      # Redmine login
      successful_authentication(user)
      # Restore return_to for redirect (successful_authentication handles redirect,
      # but if it doesn't, fall through)
    else
      flash[:error] = l(:notice_account_not_activated_yet)
      redirect_to signin_path
    end
  end

  # OmniAuth failure callback
  def failure
    error_type = params[:message] || 'unknown'
    Rails.logger.warn { "RedmineHelmholtzOidc: Auth failure — #{error_type}" }
    flash[:error] = l(:error_helmholtz_oidc_auth_failed, message: error_type)
    redirect_to signin_path
  end

  private

  def find_or_provision_user(auth, claims)
    voperson_id = claims['voperson_id'].presence || auth.uid

    # 1. By OIDC identifier (primary — stable across email changes)
    user = User.find_by(oidc_identifier: voperson_id)

    # 2. By email (link existing account on first OIDC login)
    unless user
      email = claims['email']
      if email.present?
        user = User.find_by(mail: email)
        user&.update_column(:oidc_identifier, voperson_id) if user # link existing account
      end
    end

    # 3. JIT provision
    if user.nil? && auto_registration?
      user = jit_provision(claims, voperson_id)
    end

    user
  end

  def jit_provision(claims, voperson_id)
    email = claims['email']
    unless email.present?
      Rails.logger.warn { 'RedmineHelmholtzOidc: Cannot provision — no email in claims' }
      return nil
    end

    unless allowed_domain?(email)
      Rails.logger.warn { "RedmineHelmholtzOidc: Email domain not allowed — #{email.split('@').last}" }
      return nil
    end

    User.create!(
      login: generate_login(claims, voperson_id),
      mail: email,
      firstname: claims['given_name'].presence || 'Helmholtz',
      lastname: claims['family_name'].presence || 'User',
      oidc_identifier: voperson_id,
      generate_password: true,
      status: User::STATUS_ACTIVE
    )
  rescue ActiveRecord::RecordInvalid => e
    Rails.logger.error { "RedmineHelmholtzOidc: JIT provision failed — #{e.message}" }
    nil
  end

  def generate_login(claims, voperson_id)
    base = claims['preferred_username'].presence ||
           voperson_id&.split('@')&.first ||
           claims['email']&.split('@')&.first ||
           'helmholtz_user'

    login = base.gsub(/[^a-zA-Z0-9_\-.]/, '_')[0..59] # Redmine login max 60 chars
    counter = 0
    original = login

    while User.where(login: login).exists?
      counter += 1
      suffix = "_#{counter}"
      login = "#{original[0..(59 - suffix.length)]}#{suffix}"
    end

    login
  end

  def auto_registration?
    Setting.plugin_redmine_helmholtz_oidc['auto_registration'] == true ||
      Setting.plugin_redmine_helmholtz_oidc['auto_registration'] == 'true'
  end

  def allowed_domain?(email)
    domains = Setting.plugin_redmine_helmholtz_oidc['allowed_domains'].to_s.strip
    return true if domains.blank?

    allowed = domains.split(',').map(&:strip).reject(&:blank?)
    return true if allowed.empty?

    email_domain = email.split('@').last&.downcase
    allowed.any? { |d| email_domain == d.downcase }
  end
end
