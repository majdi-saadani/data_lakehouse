"""automation: wheel lookup, config location, and the purge + push sequence with a fake gateway."""

import os
from pathlib import Path

import pytest

from data_lakehouse.automation import __main__ as automation


def test_project_root_is_the_folder_with_pyproject():
    assert (automation.find_project_root() / "pyproject.toml").is_file()


def test_config_comes_from_config_folder(tmp_path):
    with pytest.raises(FileNotFoundError, match="copy config.example/dev.yaml"):
        automation.config_path(tmp_path, "dev")

    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "dev.yaml").write_text("databricks: {}", encoding="utf-8")
    assert automation.config_path(tmp_path, "dev") == tmp_path / "config" / "dev.yaml"


def test_latest_wheel_is_the_newest_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        automation.get_latest_wheel(tmp_path)

    old, new = tmp_path / "data_lakehouse-0.1.1-py3-none-any.whl", tmp_path / "data_lakehouse-0.1.2-py3-none-any.whl"
    old.write_bytes(b"")
    new.write_bytes(b"")
    os.utime(old, (1_000, 1_000))

    assert automation.get_latest_wheel(tmp_path) == new


class FakeVolumes:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def purge_volume(self, path: Path) -> None:
        self.calls.append(("purge", path.as_posix()))

    def upload_file_to_volume(self, src_path: Path, dest_path: Path) -> bool:
        self.calls.append(("upload", src_path.name, dest_path.as_posix()))
        return True


def test_main_purges_the_wheels_volume_then_uploads_the_new_wheel(monkeypatch, tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "dev.yaml").write_text("databricks: {}", encoding="utf-8")
    volumes = FakeVolumes()

    class FakeGateway:
        def __init__(self, config_path: Path) -> None:
            assert config_path == tmp_path / "config" / "dev.yaml"
            self.volume_management = volumes

    def fake_build(project_root: Path) -> None:
        (project_root / "dist").mkdir()
        (project_root / "dist" / "data_lakehouse-0.1.57-py3-none-any.whl").write_bytes(b"")

    monkeypatch.setattr(automation, "find_project_root", lambda: tmp_path)
    monkeypatch.setattr(automation, "DatabricksRESTAPIGateway", FakeGateway)
    monkeypatch.setattr(automation, "build_wheel", fake_build)

    automation.main(["--env", "dev"])

    assert volumes.calls == [
        ("purge", "/Volumes/lakehouse_dev/ops/wheels"),
        ("upload", "data_lakehouse-0.1.57-py3-none-any.whl",
         "/Volumes/lakehouse_dev/ops/wheels/data_lakehouse-0.1.57-py3-none-any.whl"),
    ]
