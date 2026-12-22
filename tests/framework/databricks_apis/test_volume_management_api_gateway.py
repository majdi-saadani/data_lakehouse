"""REST gateway and Volume sub-gateway, on a fake HTTP layer (requests.request replaced)."""

import json
from pathlib import Path

import pytest

from data_lakehouse.framework.databricks_apis import databricks_rest_api_gateway
from data_lakehouse.framework.databricks_apis.api_exception import DatabricksAPIException
from data_lakehouse.framework.databricks_apis.databricks_rest_api_gateway import DatabricksRESTAPIGateway

HOST = "https://dbc-test.cloud.databricks.com"


class FakeResponse:
    def __init__(self, status_code: int = 200, body: dict | None = None, raw: bytes | None = None) -> None:
        self.status_code = status_code
        self.content = raw if raw is not None else json.dumps(body or {}).encode()
        self._body = body or {}

    def json(self) -> dict:
        return self._body


class FakeHttp:
    """Answers each call with the next scripted response (the last one is repeated)."""

    def __init__(self, *responses: FakeResponse) -> None:
        self.responses = list(responses) or [FakeResponse()]
        self.calls: list[dict] = []

    def request(self, method, url, **kwargs) -> FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


@pytest.fixture
def config(tmp_path) -> Path:
    path = tmp_path / "dev.yaml"
    path.write_text(f"databricks:\n  host: {HOST}/\n  token: test-token\n", encoding="utf-8")
    return path


def use_http(monkeypatch, *responses: FakeResponse) -> FakeHttp:
    http = FakeHttp(*responses)
    monkeypatch.setattr(databricks_rest_api_gateway.requests, "request", http.request)
    return http


def test_host_without_https_is_refused(tmp_path):
    path = tmp_path / ".auth_databricks.yaml"
    path.write_text("databricks:\n  host: http://dbc-test.cloud.databricks.com\n  token: test-token\n", encoding="utf-8")

    with pytest.raises(ValueError, match="must start with https://"):
        DatabricksRESTAPIGateway(path)


def test_upload_puts_the_file_with_the_token(monkeypatch, config, tmp_path):
    http = use_http(monkeypatch)
    wheel = tmp_path / "data_lakehouse-0.1.57-py3-none-any.whl"
    wheel.write_bytes(b"wheel-bytes")

    DatabricksRESTAPIGateway(config).volume_management.upload_file_to_volume(
        src_path=wheel, dest_path=Path("/Volumes/lakehouse_dev/ops/wheels") / wheel.name)

    [call] = http.calls
    assert call["method"] == "PUT"
    assert call["url"] == f"{HOST}/api/2.0/fs/files/Volumes/lakehouse_dev/ops/wheels/{wheel.name}?overwrite=true"
    assert call["headers"] == {"Authorization": "Bearer test-token"}
    assert call["data"] == b"wheel-bytes"


def test_list_reads_every_page_and_skips_directories(monkeypatch, config):
    use_http(monkeypatch,
             FakeResponse(body={"contents": [{"path": "/Volumes/v/a.whl"}, {"path": "/Volumes/v/sub", "is_directory": True}],
                                "next_page_token": "p2"}),
             FakeResponse(body={"contents": [{"path": "/Volumes/v/b.whl"}]}))

    files = DatabricksRESTAPIGateway(config, cached=False).volume_management.list_files_in_volume(Path("/Volumes/v"))

    assert files == [Path("/Volumes/v/a.whl"), Path("/Volumes/v/b.whl")]


def test_purge_deletes_every_file(monkeypatch, config):
    http = use_http(monkeypatch,
                    FakeResponse(body={"contents": [{"path": "/Volumes/v/a.whl"}, {"path": "/Volumes/v/b.whl"}]}),
                    FakeResponse())

    DatabricksRESTAPIGateway(config, cached=False).volume_management.purge_volume(Path("/Volumes/v"))

    deletes = [call["url"] for call in http.calls if call["method"] == "DELETE"]
    assert deletes == [f"{HOST}/api/2.0/fs/files/Volumes/v/a.whl", f"{HOST}/api/2.0/fs/files/Volumes/v/b.whl"]


def test_identical_gets_are_cached(monkeypatch, config):
    http = use_http(monkeypatch, FakeResponse(body={"contents": []}))
    gateway = DatabricksRESTAPIGateway(config)

    gateway.volume_management.list_files_in_volume(Path("/Volumes/v"))
    gateway.volume_management.list_files_in_volume(Path("/Volumes/v"))

    assert len(http.calls) == 1


@pytest.mark.parametrize("response, error_code, message", [
    (FakeResponse(404, {"error_code": "NOT_FOUND", "message": "no such volume"}), "NOT_FOUND", "no such volume"),
    (FakeResponse(502, raw=b"<html>bad gateway</html>"), "", "bad gateway"),
])
def test_http_errors_become_databricks_api_exceptions(monkeypatch, config, response, error_code, message):
    use_http(monkeypatch, response)

    with pytest.raises(DatabricksAPIException) as excinfo:
        DatabricksRESTAPIGateway(config).volume_management.delete_file_from_volume(Path("/Volumes/v/a.whl"))

    assert excinfo.value.status_code == response.status_code
    assert excinfo.value.error_code == error_code
    assert message in excinfo.value.message
