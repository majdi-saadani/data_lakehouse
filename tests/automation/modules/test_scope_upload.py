"""scope_upload: reading .scope_definition.yaml, upload, remote check, on a fake Secrets API."""

from types import SimpleNamespace

import pytest

from automation.modules import scope_upload


class FakeSecrets:
    """Remote scopes as {scope: {key: value}}."""

    def __init__(self, remote: dict[str, dict[str, str]]) -> None:
        self.remote = remote
        self.created: list[str] = []

    def list_scopes(self) -> list[str]:
        return list(self.remote)

    def create_scope(self, scope: str) -> None:
        self.created.append(scope)
        self.remote[scope] = {}

    def list_keys(self, scope: str) -> list[str]:
        return list(self.remote[scope])

    def put_secret(self, scope: str, key: str, value: str) -> None:
        self.remote[scope][key] = value


def write(tmp_path, text: str):
    path = tmp_path / ".scope_definition.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_definition_maps_scopes_to_keys_and_values(tmp_path):
    path = write(tmp_path, 'aws-kinesis:\n  aws_access_key_id: "AKIA1"\n  aws_secret_access_key: "s3cr3t"\n')

    assert scope_upload.read_scope_definition(path) == {
        "aws-kinesis": {"aws_access_key_id": "AKIA1", "aws_secret_access_key": "s3cr3t"}}


@pytest.mark.parametrize("text, message", [
    ("aws-kinesis: [a, b]\n", "scope aws-kinesis must list its keys and values"),
    ("aws-kinesis:\n  pin: 0123\n", "aws-kinesis.pin must be a non-empty text value"),
    ("aws-kinesis:\n  token:\n", "aws-kinesis.token must be a non-empty text value"),
    ("- aws-kinesis\n", "expected one entry per scope"),
])
def test_bad_definition_is_refused_without_showing_the_value(tmp_path, text, message):
    with pytest.raises(ValueError) as excinfo:
        scope_upload.read_scope_definition(write(tmp_path, text))

    assert message in str(excinfo.value)
    assert "0123" not in str(excinfo.value) and "83" not in str(excinfo.value)


def test_upload_creates_only_missing_scopes_and_writes_every_key():
    secrets = FakeSecrets({"aws-kinesis": {"old_key": "x"}})
    definition = {"aws-kinesis": {"aws_access_key_id": "a"}, "other": {"k": "v"}}

    scope_upload.upload_scopes(SimpleNamespace(secrets=secrets), definition)

    assert secrets.created == ["other"]
    assert secrets.remote == {"aws-kinesis": {"old_key": "x", "aws_access_key_id": "a"}, "other": {"k": "v"}}


def test_remote_scopes_list_key_names_and_missing_keys_compare_them():
    remote = scope_upload.read_remote_scopes(SimpleNamespace(secrets=FakeSecrets({"aws-kinesis": {"b": "1", "a": "2"}})))
    definition = {"aws-kinesis": {"a": "x", "c": "y"}, "absent": {"k": "v"}}

    assert remote == {"aws-kinesis": ["a", "b"]}
    assert scope_upload.missing_keys(definition, remote) == {"aws-kinesis": ["c"], "absent": ["k"]}
    assert scope_upload.missing_keys({"aws-kinesis": {"a": "x"}}, remote) == {}


def test_check_only_uploads_nothing_and_fails_when_keys_are_missing(monkeypatch, tmp_path):
    secrets = FakeSecrets({})
    monkeypatch.setattr(scope_upload, "SCOPE_DEFINITION_FILE", write(tmp_path, 'aws-kinesis:\n  k: "v"\n'))
    monkeypatch.setattr(scope_upload, "connect", lambda: SimpleNamespace(secrets=secrets))

    with pytest.raises(SystemExit):
        scope_upload.main(["--check-only"])
    assert secrets.remote == {}

    scope_upload.main([])
    assert secrets.remote == {"aws-kinesis": {"k": "v"}}
