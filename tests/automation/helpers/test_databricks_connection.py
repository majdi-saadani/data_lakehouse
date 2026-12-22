"""databricks_connection: the auth file lives at the repository root, the gateway is built from it."""

import pytest

from automation.helpers import databricks_connection


def test_auth_file_is_at_the_repository_root():
    assert (databricks_connection.PROJECT_ROOT / "pyproject.toml").is_file()
    assert databricks_connection.AUTH_FILE == databricks_connection.PROJECT_ROOT / ".auth_databricks.yaml"


def test_missing_auth_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="databricks.host and databricks.token"):
        databricks_connection.connect(tmp_path / ".auth_databricks.yaml")


def test_read_auth_gives_host_and_token(tmp_path):
    auth_file = tmp_path / ".auth_databricks.yaml"
    auth_file.write_text("databricks:\n  host: https://dbc-test.cloud.databricks.com/\n  token: test-token\n",
                         encoding="utf-8")

    assert databricks_connection.read_auth(auth_file) == {
        "host": "https://dbc-test.cloud.databricks.com", "token": "test-token"}


def test_read_auth_refuses_a_host_without_https(tmp_path):
    auth_file = tmp_path / ".auth_databricks.yaml"
    auth_file.write_text("databricks:\n  host: http://dbc-test.cloud.databricks.com\n  token: test-token\n",
                         encoding="utf-8")

    with pytest.raises(ValueError, match="must start with https://"):
        databricks_connection.read_auth(auth_file)


def test_gateway_is_built_without_cache(tmp_path):
    auth_file = tmp_path / ".auth_databricks.yaml"
    auth_file.write_text("databricks:\n  host: https://dbc-test.cloud.databricks.com\n  token: test-token\n",
                         encoding="utf-8")

    gateway = databricks_connection.connect(auth_file)

    assert gateway._cached is False
