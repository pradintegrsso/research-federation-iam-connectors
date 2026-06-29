# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "connectors" / "limesurvey" / "upstream_source" / "AuthHelmholtzAAI"

EXPECTED_FILES = {
    ".gitignore",
    "AuthHelmholtzAAI.php",
    "DbStorage.php",
    "LICENSE",
    "README.md",
    "SOURCE_MAP.md",
    "composer.json",
    "config.xml",
}


def test_limesurvey_upstream_source_contains_expected_files() -> None:
    found = {str(path.relative_to(UPSTREAM)) for path in UPSTREAM.rglob("*") if path.is_file()}

    assert found == EXPECTED_FILES


def test_limesurvey_upstream_source_map_pins_repository_and_head() -> None:
    source_map = (UPSTREAM / "SOURCE_MAP.md").read_text()

    assert "codebase.helmholtz.cloud/hifis/cloud/si/services/limesurvey/AuthHelmholtzAAI.git" in source_map
    assert "d44eacee6c944211594d5acab172bf08a61b8b76" in source_map
    assert "upstream source scaffold" in source_map
    assert "not a renamed fork" in source_map


def test_limesurvey_upstream_declares_mit_license_and_plugin_metadata() -> None:
    license_text = (UPSTREAM / "LICENSE").read_text()
    config = ET.parse(UPSTREAM / "config.xml").getroot()

    assert "MIT License" in license_text
    assert config.findtext("./metadata/name") == "AuthHelmholtzAAI"
    assert config.findtext("./metadata/license") == "MIT"
    assert config.findtext("./metadata/version") == "1.2.0"
    assert {node.text for node in config.findall("./compatibility/version")} == {"3.0", "4.0", "5.0", "6.0"}


def test_limesurvey_upstream_composer_dependency_shape() -> None:
    composer = json.loads((UPSTREAM / "composer.json").read_text())

    assert composer["license"] == "MIT"
    assert composer["require"] == {"jumbojett/openid-connect-php": "^0.9.2"}


def test_limesurvey_upstream_readme_records_key_identity_features() -> None:
    readme = (UPSTREAM / "README.md").read_text()

    assert "OpenID Connect authentication plugin" in readme
    assert "eduPersonEntitlement" in readme
    assert "multi-tenancy" in readme
    assert "soft deprovisioning" in readme
    assert "Remote-API (LSRC2)" in readme


def test_limesurvey_upstream_source_contains_expected_auth_settings() -> None:
    source = (UPSTREAM / "AuthHelmholtzAAI.php").read_text()

    for setting in [
        "oidc_issuer",
        "oidc_client_id",
        "oidc_client_secret",
        "authuser_id",
        "authuser_entitlements",
        "required_entitlements",
        "auto_create_user",
        "permission_create_survey",
        "allow_remote_control_auth",
        "revoke_oauth_token",
    ]:
        assert setting in source


def test_limesurvey_upstream_php_files_are_syntax_valid_when_php_is_available() -> None:
    php = shutil.which("php")
    if php is None:
        return

    for path in sorted(UPSTREAM.glob("*.php")):
        result = subprocess.run(
            [php, "-l", str(path)],
            cwd=ROOT,
            check=False,
            text=True,
            capture_output=True,
        )
        assert result.returncode == 0, result.stderr or result.stdout
