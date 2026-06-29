# frozen_string_literal: true

class ResearchFederationOidcController < ApplicationController
  skip_before_action :check_if_login_required

  # Handles the OmniAuth callback once the identity provider returns control.
  def callback
    auth = request.env['omniauth.auth']
    unless auth
      flash[:error] = l(:error_research_federation_oidc_no_auth_data)
      redirect_to signin_path
      return
    end

    claims = auth.extra.raw_info
    user = find_or_provision_user(auth, claims)

    unless user
      flash[:error] = l(:error_research_federation_oidc_provision_failed)
      redirect_to signin_path
      return
    end

    entitlements = Array(claims['eduperson_entitlement'] || claims['entitlements'])
    RedmineResearchFederationOidc::GroupSync.sync(user, entitlements)

    if user.active?
      # Regenerate the session after reading the auth payload to avoid session
      # fixation; Redmine's helper then establishes the authenticated session.
      reset_session
      successful_authentication(user)
    else
      flash[:error] = l(:notice_account_not_activated_yet)
      redirect_to signin_path
    end
  end

  def failure
    reason = params[:message] || 'unknown'
    Rails.logger.warn { "RedmineResearchFederationOidc: auth failure (#{reason})" }
    flash[:error] = l(:error_research_federation_oidc_auth_failed, message: reason)
    redirect_to signin_path
  end

  private

  # Resolution order: stable subject identifier, then email match (linking an
  # existing local account on first federated login), then optional JIT.
  def find_or_provision_user(auth, claims)
    subject = claims['voperson_id'].presence || auth.uid
    user = User.find_by(oidc_identifier: subject)

    if user.nil?
      email = claims['email']
      if email.present?
        user = User.find_by(mail: email)
        user&.update_column(:oidc_identifier, subject) if user
      end
    end

    if user.nil? && auto_registration?
      user = provision_user(claims, subject)
    end

    user
  end

  def provision_user(claims, subject)
    email = claims['email']
    unless email.present?
      Rails.logger.warn { 'RedmineResearchFederationOidc: provisioning skipped, no email claim' }
      return nil
    end

    unless allowed_domain?(email)
      Rails.logger.warn { 'RedmineResearchFederationOidc: provisioning skipped, domain not allowed' }
      return nil
    end

    User.create!(
      login: build_login(claims, subject),
      mail: email,
      firstname: claims['given_name'].presence || 'Federated',
      lastname: claims['family_name'].presence || 'User',
      oidc_identifier: subject,
      generate_password: true,
      status: User::STATUS_ACTIVE
    )
  rescue ActiveRecord::RecordInvalid => error
    Rails.logger.error { "RedmineResearchFederationOidc: provisioning failed (#{error.message})" }
    nil
  end

  def build_login(claims, subject)
    base = claims['preferred_username'].presence ||
           subject&.split('@')&.first ||
           claims['email']&.split('@')&.first ||
           'federated_user'

    candidate = base.gsub(/[^a-zA-Z0-9_\-.]/, '_')[0..59]
    original = candidate
    counter = 0

    while User.where(login: candidate).exists?
      counter += 1
      suffix = "_#{counter}"
      candidate = "#{original[0..(59 - suffix.length)]}#{suffix}"
    end

    candidate
  end

  def auto_registration?
    value = Setting.plugin_redmine_research_federation_oidc['auto_registration']
    value == true || value == 'true'
  end

  def allowed_domain?(email)
    raw = Setting.plugin_redmine_research_federation_oidc['allowed_domains'].to_s.strip
    return true if raw.blank?

    allowed = raw.split(',').map(&:strip).reject(&:blank?)
    return true if allowed.empty?

    domain = email.split('@').last&.downcase
    allowed.any? { |entry| domain == entry.downcase }
  end
end
