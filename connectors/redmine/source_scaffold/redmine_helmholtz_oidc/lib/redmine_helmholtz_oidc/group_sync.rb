# frozen_string_literal: true

module RedmineHelmholtzOidc
  # AARC-G069 entitlement → Redmine Group mapping
  # Pattern: urn:geant:helmholtz.de:group:GROUP[:SUB][:role=ROLE]#authority
  module GroupSync
    ENTITLEMENT_REGEX = /\Aurn:geant:helmholtz\.de:group:([^#]+)#.+\z/.freeze # FP04: frozen
    MANAGED_PREFIX_DEFAULT = 'hifis-'

    class << self
      def sync(user, entitlements)
        return unless user && Setting.plugin_redmine_helmholtz_oidc['sync_groups']

        prefix = Setting.plugin_redmine_helmholtz_oidc['managed_group_prefix'].presence ||
                 MANAGED_PREFIX_DEFAULT
        entitlements = Array(entitlements)

        target_groups = entitlements.filter_map { |ent| resolve_group(ent, prefix) }

        # Sync: add missing, remove stale (only managed-prefix groups)
        current_managed = user.groups.where(
          Group.arel_table[:lastname].matches("#{prefix}%")
        ).to_a

        to_add = target_groups - current_managed
        to_remove = current_managed - target_groups

        to_add.each { |g| g.users << user unless g.users.include?(user) }
        to_remove.each { |g| g.users.delete(user) }

        Rails.logger.info do
          "RedmineHelmholtzOidc: Group sync for #{user.login} — " \
            "added=#{to_add.size} removed=#{to_remove.size} total=#{target_groups.size}"
        end
      end

      private

      def resolve_group(entitlement, prefix)
        match = ENTITLEMENT_REGEX.match(entitlement)
        return unless match

        group_path = match[1]
        # Normalize: colons → dashes, strip role= prefix
        group_name = +"#{prefix}" # unary + for mutable string (MP02)
        group_name << group_path.gsub(':', '-').sub(/-role=/, '_')

        Group.find_or_create_by!(lastname: group_name)
      rescue ActiveRecord::RecordInvalid => e
        Rails.logger.warn { "RedmineHelmholtzOidc: Failed to create group '#{group_name}': #{e.message}" }
        nil
      end
    end
  end
end
