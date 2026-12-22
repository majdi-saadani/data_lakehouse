"""Secrets API: secret scopes and their keys. Values are only sent, never read back."""

from data_lakehouse.framework.databricks_apis.subgateway.generic_subgateway import GenericGateway


class SecretsAPIGateway(GenericGateway):
    def list_scopes(self) -> list[str]:
        response = self.call(path="secrets/scopes/list", method="GET")
        return [scope["name"] for scope in response.json().get("scopes", [])]

    def create_scope(self, scope: str) -> None:
        self.call(path="secrets/scopes/create", method="POST", content={"scope": scope})

    def list_keys(self, scope: str) -> list[str]:
        """Key names of a scope (the API never returns the values)."""
        response = self.call(path="secrets/list", method="GET", content={"scope": scope})
        return [secret["key"] for secret in response.json().get("secrets", [])]

    def put_secret(self, scope: str, key: str, value: str) -> None:
        """Creates or replaces a secret. The value travels in the request body only."""
        self.call(path="secrets/put", method="POST", content={"scope": scope, "key": key, "string_value": value})
