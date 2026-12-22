"""wheel_upload: wheel lookup and the purge + push sequence with a fake gateway."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from automation.modules import wheel_upload


def test_latest_wheel_is_the_newest_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        wheel_upload.get_latest_wheel(tmp_path)

    old, new = tmp_path / "data_lakehouse-0.1.1-py3-none-any.whl", tmp_path / "data_lakehouse-0.1.2-py3-none-any.whl"
    old.write_bytes(b"")
    new.write_bytes(b"")
    os.utime(old, (1_000, 1_000))

    assert wheel_upload.get_latest_wheel(tmp_path) == new


class FakeVolumes:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def purge_volume(self, path: Path) -> None:
        self.calls.append(("purge", path.as_posix()))

    def upload_file_to_volume(self, src_path: Path, dest_path: Path) -> bool:
        self.calls.append(("upload", src_path.name, dest_path.as_posix()))
        return True


def test_main_purges_the_wheels_volume_then_uploads_the_new_wheel(monkeypatch, tmp_path):
    volumes = FakeVolumes()

    def fake_build(project_root: Path) -> None:
        (project_root / "dist").mkdir()
        (project_root / "dist" / "data_lakehouse-0.1.57-py3-none-any.whl").write_bytes(b"")

    monkeypatch.setattr(wheel_upload, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(wheel_upload, "connect", lambda: SimpleNamespace(volume_management=volumes))
    monkeypatch.setattr(wheel_upload, "build_wheel", fake_build)

    wheel_upload.main(["--env", "dev"])

    assert volumes.calls == [
        ("purge", "/Volumes/lakehouse_dev/ops/wheels"),
        ("upload", "data_lakehouse-0.1.57-py3-none-any.whl",
         "/Volumes/lakehouse_dev/ops/wheels/data_lakehouse-0.1.57-py3-none-any.whl"),
    ]
