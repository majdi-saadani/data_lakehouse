"""bundle_deploy: CLI environment from the auth file, validate then deploy, on a fake subprocess."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from automation.modules import bundle_deploy


def test_cli_environment_takes_only_the_auth_file(monkeypatch):
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "DEFAULT")
    monkeypatch.setenv("DATABRICKS_TOKEN", "token-of-another-workspace")

    env = bundle_deploy.cli_environment({"host": "https://dbc-test.cloud.databricks.com", "token": "test-token"})

    assert env["DATABRICKS_HOST"] == "https://dbc-test.cloud.databricks.com"
    assert env["DATABRICKS_TOKEN"] == "test-token"
    assert "DATABRICKS_CONFIG_PROFILE" not in env
    assert not Path(env["DATABRICKS_CONFIG_FILE"]).exists()
    assert env["PATH"] == os.environ["PATH"]


@pytest.fixture
def cli(monkeypatch, tmp_path):
    """Fake CLI: records the commands, answers each with the next return code (0 when none is left)."""
    auth_file = tmp_path / ".auth_databricks.yaml"
    auth_file.write_text("databricks:\n  host: https://dbc-test.cloud.databricks.com\n  token: test-token\n",
                         encoding="utf-8")
    fake = SimpleNamespace(commands=[], return_codes=[])

    def run(command, **kwargs):
        fake.commands.append(command[1:])
        return SimpleNamespace(returncode=fake.return_codes.pop(0) if fake.return_codes else 0)

    monkeypatch.setattr(bundle_deploy, "AUTH_FILE", auth_file)
    monkeypatch.setattr(bundle_deploy.shutil, "which", lambda name: "databricks")
    monkeypatch.setattr(bundle_deploy.subprocess, "run", run)
    return fake


def test_main_validates_then_deploys(cli):
    bundle_deploy.main([])

    assert cli.commands == [["bundle", "validate", "--target", "dev"], ["bundle", "deploy", "--target", "dev"]]


def test_validate_only_deploys_nothing(cli):
    bundle_deploy.main(["--validate-only"])

    assert cli.commands == [["bundle", "validate", "--target", "dev"]]


def test_failed_validation_stops_before_deploy(cli):
    cli.return_codes = [1]

    with pytest.raises(SystemExit):
        bundle_deploy.main([])
    assert cli.commands == [["bundle", "validate", "--target", "dev"]]


def test_missing_cli_is_reported(monkeypatch):
    monkeypatch.setattr(bundle_deploy.shutil, "which", lambda name: None)

    with pytest.raises(FileNotFoundError, match="Databricks CLI not found"):
        bundle_deploy.run_bundle("validate", "dev", {})
