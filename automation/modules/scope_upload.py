"""Upload the secret scopes of .scope_definition.yaml, then check them: python -m automation scope_upload [--check-only].

.scope_definition.yaml sits at the repository root and is git-ignored. One entry per scope, then its keys:

    aws-kinesis:
      aws_access_key_id: "..."
      aws_secret_access_key: "..."

A missing scope is created and every key of the file is written (an existing value is replaced); keys that
exist only on Databricks are left as they are. Values are never logged: the check compares key names only.
"""

import argparse
from pathlib import Path

import yaml

from automation.helpers.databricks_connection import PROJECT_ROOT, connect
from data_lakehouse.framework.databricks_apis.databricks_rest_api_gateway import DatabricksRESTAPIGateway
from data_lakehouse.framework.logging import configure_logging, get_logger

log = get_logger(__name__)

SCOPE_DEFINITION_FILE = PROJECT_ROOT / ".scope_definition.yaml"


def read_scope_definition(path: Path) -> dict[str, dict[str, str]]:
    """{scope: {key: value}}. ValueError if the file has another shape or a value is not a non-empty string."""
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found: one entry per scope, then its keys and values")
    with open(path, encoding="utf-8") as file:
        definition = yaml.safe_load(file) or {}

    if not isinstance(definition, dict):
        raise ValueError(f"{path.name}: expected one entry per scope")
    for scope, secrets in definition.items():
        if not isinstance(secrets, dict):
            raise ValueError(f"{path.name}: scope {scope} must list its keys and values")
        for key, value in secrets.items():
            if not isinstance(value, str) or not value:   # never put the value itself in the message
                raise ValueError(f"{path.name}: {scope}.{key} must be a non-empty text value (put it in quotes)")
    return definition


def upload_scopes(gateway: DatabricksRESTAPIGateway, definition: dict[str, dict[str, str]]) -> None:
    """Creates the missing scopes, then writes every key of the definition."""
    remote_scopes = gateway.secrets.list_scopes()
    for scope, secrets in definition.items():
        if scope not in remote_scopes:
            gateway.secrets.create_scope(scope)
            log.info("scope_created", scope=scope)
        for key, value in secrets.items():
            gateway.secrets.put_secret(scope, key, value)
        log.info("scope_uploaded", scope=scope, keys=sorted(secrets))


def read_remote_scopes(gateway: DatabricksRESTAPIGateway) -> dict[str, list[str]]:
    """Every secret scope of the workspace with its key names (no value)."""
    return {scope: sorted(gateway.secrets.list_keys(scope)) for scope in gateway.secrets.list_scopes()}


def missing_keys(definition: dict[str, dict[str, str]], remote_scopes: dict[str, list[str]]) -> dict[str, list[str]]:
    """Keys of the definition not found on Databricks, by scope: empty when everything is uploaded."""
    missing = {scope: sorted(set(secrets) - set(remote_scopes.get(scope, []))) for scope, secrets in definition.items()}
    return {scope: keys for scope, keys in missing.items() if keys}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m automation scope_upload", description=__doc__.splitlines()[0])
    parser.add_argument("--check-only", action="store_true", help="Compare the file with Databricks, upload nothing")
    args = parser.parse_args(argv)

    configure_logging(log_level="INFO", environment="local")
    definition = read_scope_definition(SCOPE_DEFINITION_FILE)
    gateway = connect()

    if not args.check_only:
        upload_scopes(gateway, definition)

    remote_scopes = read_remote_scopes(gateway)
    log.info("remote_scopes", scopes=remote_scopes)
    missing = missing_keys(definition, remote_scopes)
    if missing:
        log.error("scope_keys_missing", missing=missing)
        raise SystemExit(1)
    log.info("scopes_checked", scopes=sorted(definition))
