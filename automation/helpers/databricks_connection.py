"""Local connection to Databricks: host and token read from .auth_databricks.yaml, at the repository root.

The file is git-ignored and never leaves this machine:

    databricks:
      host: https://<workspace>.cloud.databricks.com
      token: <personal access token>
"""

from pathlib import Path

import yaml

from data_lakehouse.framework.databricks_apis.databricks_rest_api_gateway import DatabricksRESTAPIGateway

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AUTH_FILE = PROJECT_ROOT / ".auth_databricks.yaml"


def connect(auth_file: Path = AUTH_FILE) -> DatabricksRESTAPIGateway:
    """The REST gateway, without cache: automation reads back what it has just written."""
    _require(auth_file)
    return DatabricksRESTAPIGateway(config_path=auth_file, cached=False)


def read_auth(auth_file: Path = AUTH_FILE) -> dict[str, str]:
    """{"host": ..., "token": ...} of the auth file, for tools that are not the REST gateway (Databricks CLI)."""
    _require(auth_file)
    with open(auth_file, encoding="utf-8") as file:
        databricks = yaml.safe_load(file)["databricks"]
    host = str(databricks["host"]).rstrip("/")
    if not host.startswith("https://"):
        raise ValueError(f"{auth_file.name}: databricks.host must start with https:// (the token is sent to it)")
    return {"host": host, "token": str(databricks["token"])}


def _require(auth_file: Path) -> None:
    if not auth_file.is_file():
        raise FileNotFoundError(f"{auth_file} not found: create it with databricks.host and databricks.token")
