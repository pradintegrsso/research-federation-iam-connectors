# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCAFFOLD = ROOT / "connectors" / "redmine" / "source_scaffold" / "redmine_helmholtz_oidc"

EXPECTED_FILES = {
    "init.rb",
    "Gemfile",
    "lib/redmine_helmholtz_oidc.rb",
    "lib/redmine_helmholtz_oidc/hooks.rb",
    "lib/redmine_helmholtz_oidc/group_sync.rb",
    "app/controllers/helmholtz_oidc_controller.rb",
    "app/views/hooks/_helmholtz_oidc_login_button.html.erb",
    "app/views/hooks/_helmholtz_oidc_head.html.erb",
    "app/views/settings/_redmine_helmholtz_oidc_settings.html.erb",
    "config/routes.rb",
    "config/locales/en.yml",
    "config/locales/de.yml",
    "db/migrate/001_add_oidc_identifier_to_users.rb",
    "test/test_helper.rb",
    "test/integration/oidc_login_flow_test.rb",
    "test/unit/group_sync_test.rb",
    "SOURCE_MAP.md",
}


def test_redmine_source_scaffold_contains_expected_files() -> None:
    found = {
        str(path.relative_to(SCAFFOLD))
        for path in SCAFFOLD.rglob("*")
        if path.is_file()
    }

    assert found == EXPECTED_FILES


def test_redmine_source_map_preserves_provenance() -> None:
    source_map = (SCAFFOLD / "SOURCE_MAP.md").read_text()

    assert "REDMINE_HELMHOLTZ_OIDC_PLUGIN_BUNDLE.md" in source_map
    assert "Status: source scaffold, not production-validated Redmine plugin." in source_map
    assert source_map.count("- FILE ") == 16


def test_redmine_scaffold_keeps_expected_security_shape() -> None:
    login_button = (SCAFFOLD / "app/views/hooks/_helmholtz_oidc_login_button.html.erb").read_text()
    oidc_config = (SCAFFOLD / "lib/redmine_helmholtz_oidc.rb").read_text()
    controller = (SCAFFOLD / "app/controllers/helmholtz_oidc_controller.rb").read_text()
    group_sync = (SCAFFOLD / "lib/redmine_helmholtz_oidc/group_sync.rb").read_text()

    assert "method: :post" in login_button
    assert "allowed_request_methods = [:post]" in oidc_config
    assert "reset_session" in controller
    assert "oidc_identifier" in controller
    assert "ENTITLEMENT_REGEX" in group_sync
    assert "managed_group_prefix" in group_sync


def test_redmine_ruby_files_are_syntax_valid_when_ruby_is_available() -> None:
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
