# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# Local-only Redmine 6 image for RFIC-LAB-03 with the neutral research-federation
# OIDC plugin installed and its OIDC/JWT dependency bundled. No production
# deployment, no real federation, no secrets baked in.
FROM redmine:6

# The plugin's transitive OIDC dependencies (json, etc.) may need recompiling a
# native C extension, but the slim runtime image purges its build toolchain after
# building Redmine's own bundle. Restore a C toolchain so bundle install can
# build native gems.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

# The neutral, Apache-2.0 plugin from this repository (build context is the repo
# root). Redmine's own Gemfile globs plugins/*/Gemfile, so copying the plugin in
# lets bundle install pull its OIDC token-verification dependency chain.
COPY connectors/redmine/generic_scaffold/redmine_research_federation_oidc \
     /usr/src/redmine/plugins/redmine_research_federation_oidc

RUN set -eux; \
    cd /usr/src/redmine; \
    bundle config set --local frozen false; \
    bundle install; \
    # bundle install ran as root and created root-owned bundler cache dirs; the
    # stock entrypoint drops to the `redmine` user at boot and must be able to
    # write its bundler cache, so hand ownership back.
    chown -R redmine:redmine /home/redmine/.bundle /usr/local/bundle

# The stock redmine entrypoint runs db:migrate + redmine:plugins:migrate on
# start; entrypoint.sh below just adds a plugin-migrate safety net before it.
COPY labs/redmine-oidc/redmine/entrypoint.sh /rfic-entrypoint.sh
RUN chmod +x /rfic-entrypoint.sh
ENTRYPOINT ["/rfic-entrypoint.sh"]
CMD ["rails", "server", "-b", "0.0.0.0"]
