# frozen_string_literal: true

module RedmineResearchFederationOidc
  # Maps AARC-G069 group entitlements onto Redmine groups.
  #
  # An AARC-G069 entitlement has the shape:
  #   urn:geant:<NAMESPACE>:group:<GROUP>[:<SUBGROUP>...][:role=<ROLE>]#<AUTHORITY>
  #
  # The <NAMESPACE> is operator-configured (see the `entitlement_namespace`
  # setting) rather than hard-coded, so the same plugin serves any GEANT/AARC
  # federation namespace. Only groups carrying the managed prefix are ever
  # created, joined, or removed; pre-existing local groups are never touched.
  module GroupSync
    NEUTRAL_PREFIX_DEFAULT = 'fed-'
    NEUTRAL_NAMESPACE_DEFAULT = 'example.org'

    class << self
      def sync(user, entitlements)
        return unless user
        return unless plugin_setting('sync_groups')

        prefix = plugin_setting('managed_group_prefix').to_s.strip
        prefix = NEUTRAL_PREFIX_DEFAULT if prefix.empty?

        regex = entitlement_regex
        desired = Array(entitlements).filter_map do |entitlement|
          resolve_group(entitlement, regex, prefix)
        end

        managed = user.groups.where(
          Group.arel_table[:lastname].matches("#{prefix}%")
        ).to_a

        to_add = desired - managed
        to_remove = managed - desired

        to_add.each { |group| group.users << user unless group.users.include?(user) }
        to_remove.each { |group| group.users.delete(user) }

        Rails.logger.info do
          'RedmineResearchFederationOidc: group sync for ' \
            "#{user.login} added=#{to_add.size} removed=#{to_remove.size} " \
            "desired=#{desired.size}"
        end
      end

      # Build the parsing regex from the configured namespace. The namespace is
      # regex-escaped so that dots in it are treated literally.
      def entitlement_regex
        namespace = plugin_setting('entitlement_namespace').to_s.strip
        namespace = NEUTRAL_NAMESPACE_DEFAULT if namespace.empty?
        escaped = Regexp.escape(namespace)
        /\Aurn:geant:#{escaped}:group:([^#]+)#.+\z/
      end

      private

      def plugin_setting(key)
        Setting.plugin_redmine_research_federation_oidc[key]
      rescue StandardError
        nil
      end

      def resolve_group(entitlement, regex, prefix)
        match = regex.match(entitlement.to_s)
        return unless match

        group_path = match[1]
        normalized = group_path.gsub(':', '-').sub(/-role=/, '_')
        group_name = +prefix
        group_name << normalized

        Group.find_or_create_by!(lastname: group_name)
      rescue ActiveRecord::RecordInvalid => error
        Rails.logger.warn do
          "RedmineResearchFederationOidc: could not create group: #{error.message}"
        end
        nil
      end
    end
  end
end
