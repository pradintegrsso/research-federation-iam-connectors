#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# Thin wrapper over the stock redmine entrypoint. The stock entrypoint already
# runs db:migrate and redmine:plugins:migrate; this only guarantees the plugin
# migration ran (idempotent) so the durable-subject column exists before the
# server accepts logins. Lab-only; no production behaviour.
set -eu

# Defer to the stock image entrypoint for DB wait + core migrations + server.
# It execs the CMD at the end, so run plugin migrate first in a subshell once
# the DB is reachable is handled by the stock flow; we simply ensure the plugin
# migration is applied by exporting the flag the stock entrypoint honours.
export REDMINE_PLUGINS_MIGRATE="${REDMINE_PLUGINS_MIGRATE:-true}"

exec /docker-entrypoint.sh "$@"
