import json
import logging
from pathlib import Path
from typing import Dict

import requests
import yaml
from cachetools import TTLCache

from sensor_lakehouse.framework.databricks_apis import subgateway
from sensor_lakehouse.framework.databricks_apis.api_exception import DatabricksAPIException

log = logging.getLogger(__name__)


class DatabricksRESTAPIGateway:
    """
    Gateway REST API Databricks. Lit host + token depuis un YAML de config,
    fait les vrais appels HTTP, et expose les sous-gateways métier.
    """

    def __init__(self, config_path: Path, cached: bool = True, cache_ttl_seconds: int = 10):
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)

        host = config["databricks"]["host"].rstrip("/")
        token = config["databricks"]["token"]

        self._headers = {"Authorization": f"Bearer {token}"}
        self._workspace_url = f"{host}/api"
        self._cached = cached
        self._cache = TTLCache(maxsize=1024, ttl=cache_ttl_seconds)


        self.volume_management = subgateway.VolumeManagementAPIGateway(self, version="2.0")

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
                resp = self._make_request(http_path, json_par, method, multipart_content, params_par,raw_content)

            if resp.status_code not in [200, 204]:
                try:
                    content_json = json.loads(resp.content)
                    message = content_json.get("message")
                    error_code = content_json.get("error_code")
                    raise DatabricksAPIException(resp.status_code, error_code, message)
                except json.decoder.JSONDecodeError:
                    raise DatabricksAPIException(resp.status_code, "", str(resp.content))

            log.debug(f"{resp.status_code} {resp.content}")
            return resp

        except Exception as e:
            log.critical(f"Erreur critique en communiquant avec {http_path}")
            log.exception(e)
            raise e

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