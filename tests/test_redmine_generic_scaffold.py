# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import List


ROOT = Path(__file__).resolve().parents[1]
SCAFFOLD = (
    ROOT
    / "connectors"
    / "redmine"
    / "generic_scaffold"
    / "redmine_research_federation_oidc"
)

EXPECTED_FILES = {
    "init.rb",
    "Gemfile",
    "lib/redmine_research_federation_oidc.rb",
    "lib/redmine_research_federation_oidc/hooks.rb",
    "lib/redmine_research_federation_oidc/group_sync.rb",
    "app/controllers/research_federation_oidc_controller.rb",
    "app/views/hooks/_research_federation_oidc_login_button.html.erb",
    "app/views/hooks/_research_federation_oidc_head.html.erb",
    "app/views/settings/_research_federation_oidc_settings.html.erb",
    "config/routes.rb",
    "config/locales/en.yml",
    "config/locales/de.yml",
    "db/migrate/001_add_oidc_identifier_to_users.rb",
    "NEUTRALIZATION_NOTES.md",
}

# Plugin code tree excludes the prose NEUTRALIZATION_NOTES.md, which legitimately
# states the upstream non-affiliation boundary.
def _code_files() -> List[Path]:
    files = []
    for path in SCAFFOLD.rglob("*"):
        if not path.is_file():
            continue
        if path.name == "Gemfile" or path.suffix in (".rb", ".erb", ".yml"):
            files.append(path)
    return sorted(files)


def test_generic_scaffold_contains_expected_files() -> None:
    found = {
        str(path.relative_to(SCAFFOLD))
        for path in SCAFFOLD.rglob("*")
        if path.is_file()
    }

    assert found == EXPECTED_FILES


def test_generic_scaffold_states_original_neutral_provenance() -> None:
    notes = (SCAFFOLD / "NEUTRALIZATION_NOTES.md").read_text()

    # Honest proof boundary: original Apache-2.0 work, NOT copied from the
    # upstream-licensed source_scaffold, no affiliation, offline syntax-only.
    assert "Apache License 2.0" in notes
    assert "**not** a copy, fork, or mechanical" in notes
    assert "**not affiliated**" in notes
    assert "redmine_helmholtz_oidc" in notes  # names the boundary it is NOT derived from
    assert "local_runtime_tested" in notes
    assert "No production Redmine" in notes


def test_generic_scaffold_keeps_post_only_login_init() -> None:
    login_button = (
        SCAFFOLD / "app/views/hooks/_research_federation_oidc_login_button.html.erb"
    ).read_text()
    oidc_config = (
        SCAFFOLD / "lib/redmine_research_federation_oidc.rb"
    ).read_text()
    routes = (SCAFFOLD / "config/routes.rb").read_text()

    assert "method: :post" in login_button
    assert "post '/auth/research_federation'" in routes
    assert "Rails.application.config.middleware.use" not in oidc_config


def test_generic_scaffold_keeps_pkce_state_nonce() -> None:
    oidc_config = (
        SCAFFOLD / "lib/redmine_research_federation_oidc.rb"
    ).read_text()

    assert "code_challenge_method: 'S256'" in oidc_config
    assert "SESSION_STATE_KEY" in oidc_config
    assert "SESSION_NONCE_KEY" in oidc_config
    assert "validate_state!" in oidc_config
    assert "invalid OIDC nonce" in oidc_config
    # Discovery-authoritative endpoints, not hand-pinned URLs.
    assert ".well-known/openid-configuration" in oidc_config


def test_generic_scaffold_verifies_id_token_against_jwks() -> None:
    oidc_config = (
        SCAFFOLD / "lib/redmine_research_federation_oidc.rb"
    ).read_text()

    assert "JWT.decode" in oidc_config
    assert "jwks_uri" in oidc_config
    assert "verify_aud: true" in oidc_config
    assert "verify_iss: true" in oidc_config


def test_generic_scaffold_session_reset_and_durable_link() -> None:
    controller = (
        SCAFFOLD / "app/controllers/research_federation_oidc_controller.rb"
    ).read_text()

    assert "self.logged_user = user" in controller
    assert "successful_authentication" not in controller
    assert "oidc_identifier" in controller
    assert "joins(:email_address)" in controller
    assert "User.find_by(mail:" not in controller


def test_generic_scaffold_group_sync_is_managed_prefix_only() -> None:
    group_sync = (
        SCAFFOLD / "lib/redmine_research_federation_oidc/group_sync.rb"
    ).read_text()

    # Managed-prefix-only add/remove: the matcher is built from the prefix and
    # both add and remove sets are derived from the managed set.
    assert "managed_group_prefix" in group_sync
    assert "matches(\"#{prefix}%\")" in group_sync
    assert "to_add" in group_sync
    assert "to_remove" in group_sync


def test_generic_scaffold_namespace_is_configurable_not_hardcoded() -> None:
    group_sync = (
        SCAFFOLD / "lib/redmine_research_federation_oidc/group_sync.rb"
    ).read_text()

    # The entitlement regex must be built from the configured namespace, NOT a
    # literal federation namespace baked into the pattern.
    assert "entitlement_namespace" in group_sync
    assert "Regexp.escape(namespace)" in group_sync
    # The neutral managed-group prefix default is "fed-", not "hifis-".
    assert "fed-" in group_sync


def test_generic_scaffold_has_no_upstream_branding_in_code() -> None:
    # The neutral plugin code/locales/views must carry NO Helmholtz/HIFIS
    # branding and NO hardcoded 'helmholtz.de' namespace or 'hifis-' prefix.
    # (The prose NEUTRALIZATION_NOTES.md is excluded: it legitimately states the
    # non-affiliation boundary.)
    for path in _code_files():
        text = path.read_text()
        lowered = text.lower()
        assert "helmholtz" not in lowered, f"branding leak in {path}"
        assert "hifis" not in lowered, f"branding leak in {path}"
        assert "helmholtz.de" not in lowered, f"hardcoded namespace in {path}"


def test_generic_scaffold_ruby_files_are_syntax_valid_when_ruby_is_available() -> None:
    ruby = shutil.which("ruby")
    if ruby is None:
        return

    ruby_files = sorted(SCAFFOLD.rglob("*.rb"))
    assert ruby_files

    for path in ruby_files:
        result = subprocess.run(
            [ruby, "-c", str(path)],
            cwd=ROOT,
            check=False,
            text=True,
            capture_output=True,
        )
        assert result.returncode == 0, result.stderr or result.stdout
