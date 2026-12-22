"""Secrets sub-gateway: paths, methods and bodies sent to the REST gateway (faked)."""

from data_lakehouse.framework.databricks_apis.subgateway import SecretsAPIGateway


class FakeResponse:
    def __init__(self, body: dict) -> None:
        self._body = body

    def json(self) -> dict:
        return self._body


class FakeRestGateway:
    def __init__(self, body: dict | None = None) -> None:
        self.body = body or {}
        self.calls: list[tuple] = []

    def call(self, path, method, version, content=None, **kwargs):
        self.calls.append((method, f"{version}/{path}", content))
        return FakeResponse(self.body)


def test_list_scopes_and_keys_return_names():
    scopes = FakeRestGateway({"scopes": [{"name": "aws-kinesis", "backend_type": "DATABRICKS"}]})
    keys = FakeRestGateway({"secrets": [{"key": "aws_access_key_id", "last_updated_timestamp": 1}]})

    assert SecretsAPIGateway(scopes, version="2.0").list_scopes() == ["aws-kinesis"]
    assert SecretsAPIGateway(keys, version="2.0").list_keys("aws-kinesis") == ["aws_access_key_id"]
    assert keys.calls == [("GET", "2.0/secrets/list", {"scope": "aws-kinesis"})]


def test_empty_answers_give_empty_lists():
    assert SecretsAPIGateway(FakeRestGateway(), version="2.0").list_scopes() == []
    assert SecretsAPIGateway(FakeRestGateway(), version="2.0").list_keys("s") == []


def test_create_scope_and_put_secret_post_their_body():
    rest = FakeRestGateway()
    secrets = SecretsAPIGateway(rest, version="2.0")

    secrets.create_scope("aws-kinesis")
    secrets.put_secret("aws-kinesis", "aws_access_key_id", "AKIA1")

    assert rest.calls == [
        ("POST", "2.0/secrets/scopes/create", {"scope": "aws-kinesis"}),
        ("POST", "2.0/secrets/put", {"scope": "aws-kinesis", "key": "aws_access_key_id", "string_value": "AKIA1"}),
    ]
