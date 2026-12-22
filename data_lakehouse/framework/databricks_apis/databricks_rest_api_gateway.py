"""DatabricksRESTAPIGateway: the single entry point to the Databricks REST API (used by automation/ only)."""

import json
from pathlib import Path
from typing import Dict

import requests
import yaml
from cachetools import TTLCache

from data_lakehouse.framework.databricks_apis import subgateway
from data_lakehouse.framework.databricks_apis.api_exception import DatabricksAPIException
from data_lakehouse.framework.logging import get_logger

log = get_logger(__name__)


class DatabricksRESTAPIGateway:
    """Reads host and token from a YAML file (`databricks: {host, token}`: .auth_databricks.yaml for automation),
    makes the HTTP calls, and exposes one sub-gateway per API family (volume_management, secrets)."""

    def __init__(self, config_path: Path, cached: bool = True, cache_ttl_seconds: int = 10):
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        host = config["databricks"]["host"].rstrip("/")
        token = config["databricks"]["token"]
        if not host.startswith("https://"):
            raise ValueError(f"{Path(config_path).name}: databricks.host must start with https:// (the token is sent to it)")

        self._headers = {"Authorization": f"Bearer {token}"}
        self._workspace_url = f"{host}/api"
        self._cached = cached
        self._cache = TTLCache(maxsize=1024, ttl=cache_ttl_seconds)

        self.volume_management = subgateway.VolumeManagementAPIGateway(self, version="2.0")
        self.secrets = subgateway.SecretsAPIGateway(self, version="2.0")

    def call(self, path: str, method: str, version: str,
             content: Dict[str, str] = None,
             multipart_content=None,
             raw_content: bytes = None):
        params_par = None
        json_par = None
        if method == "GET":
            params_par = content
        else:
            json_par = content

        http_path = f"{self._workspace_url}/{version}/{path.removeprefix('/')}"

        try:
            if self._cached and method == "GET":
                resp = self._make_cached_request(http_path, json_par, method, multipart_content, params_par)
            else:
                resp = self._make_request(http_path, json_par, method, multipart_content, params_par, raw_content)

            if resp.status_code not in [200, 204]:
                try:
                    content_json = json.loads(resp.content)
                except json.decoder.JSONDecodeError:
                    raise DatabricksAPIException(resp.status_code, "", str(resp.content))
                raise DatabricksAPIException(resp.status_code, content_json.get("error_code"),
                                             content_json.get("message"))

            log.debug("databricks_api_response", status_code=resp.status_code, path=http_path)
            return resp

        except Exception:
            log.exception("databricks_api_call_failed", method=method, path=http_path)
            raise

    def _make_cached_request(self, http_path, json_par, method, multipart_content, params_par):
        cache_key = json.dumps({
            "http_path": http_path,
            "json_par": json_par,
            "method": method,
            "params_par": params_par
        })
        if result := self._cache.get(cache_key):
            return result
        result = self._make_request(http_path, json_par, method, multipart_content, params_par)
        self._cache[cache_key] = result
        return result

    def _make_request(self, http_path, json_par, method, multipart_content, params_par, raw_content=None):
        return requests.request(
            method,
            http_path,
            headers=self._headers,
            json=json_par,
            params=params_par,
            files=multipart_content,
            data=raw_content
        )
