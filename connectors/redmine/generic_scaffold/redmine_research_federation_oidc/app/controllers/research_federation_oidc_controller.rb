# frozen_string_literal: true

class ResearchFederationOidcController < ApplicationController
  skip_before_action :check_if_login_required

  # Starts the authorization-code flow from a POST-only Redmine route. The
  # plugin deliberately avoids mutating Rails' Rack middleware stack, because
  # Redmine 6 / Rails 7.2 freezes it before plugins are loaded.
  def login
    redirect_to(
      RedmineResearchFederationOidc.authorization_url(session),
      allow_other_host: true
    )
  rescue StandardError => error
    Rails.logger.warn { "RedmineResearchFederationOidc: login start failed (#{error.message})" }
    flash[:error] = l(:error_research_federation_oidc_auth_failed, message: error.message)
    redirect_to signin_path
  end

  # Handles the OIDC callback once the identity provider returns control.
  def callback
    if params[:error].present?
      flash[:error] = l(
        :error_research_federation_oidc_auth_failed,
        message: params[:error_description].presence || params[:error]
      )
      redirect_to signin_path
      return
    end

    claims = RedmineResearchFederationOidc.claims_from_callback(params, session)
    user = find_or_provision_user(claims)

    unless user
      flash[:error] = l(:error_research_federation_oidc_provision_failed)
      redirect_to signin_path
      return
    end

    entitlements = Array(claims['eduperson_entitlement'] || claims['entitlements'])
    RedmineResearchFederationOidc::GroupSync.sync(user, entitlements)

    if user.active?
      # Redmine's logged_user= helper regenerates the session and establishes
      # the authenticated user from this plugin controller.
      self.logged_user = user
      call_hook(:controller_account_success_authentication_after, { user: user })
      redirect_back_or_default my_page_path
    else
      flash[:error] = l(:notice_account_not_activated_yet)
      redirect_to signin_path
    end
  rescue StandardError => error
    Rails.logger.warn { "RedmineResearchFederationOidc: callback failed (#{error.message})" }
    flash[:error] = l(:error_research_federation_oidc_auth_failed, message: error.message)
    redirect_to signin_path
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
  def find_or_provision_user(claims)
    subject = claims['voperson_id'].presence || claims['sub']
    return nil unless subject.present?

    user = User.find_by(oidc_identifier: subject)

    if user.nil?
      email = claims['email']
      if email.present?
        user = User.joins(:email_address).find_by(
          email_addresses: { address: email }
        )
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
    RedmineResearchFederationOidc.truthy_setting?('auto_registration') ||
      RedmineResearchFederationOidc.truthy_env?('RESEARCH_FEDERATION_AUTO_REGISTRATION')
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
