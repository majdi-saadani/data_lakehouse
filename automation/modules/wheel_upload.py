"""Build the wheel and push it to the wheels Volume: python -m automation wheel_upload [--env dev].

Steps: clean dist/, purge the wheels Volume, bump the patch version and build, upload the new wheel.
The Volume then holds exactly one wheel, the one the notebooks install.
"""

import argparse
import shutil
import subprocess
from pathlib import Path

from automation.helpers.databricks_connection import PROJECT_ROOT, connect
from data_lakehouse.framework.logging import configure_logging, get_logger
from data_lakehouse.framework.naming import Naming

log = get_logger(__name__)


def clean_dist(dist_dir: Path) -> None:
    log.info("cleaning_dist", dist_dir=str(dist_dir))
    shutil.rmtree(dist_dir, ignore_errors=True)


def build_wheel(project_root: Path) -> None:
    log.info("building_wheel")
    subprocess.run(["poetry", "version", "patch"], check=True, cwd=project_root, capture_output=True)
    subprocess.run(["poetry", "build"], check=True, cwd=project_root, capture_output=True)


def get_latest_wheel(dist_dir: Path) -> Path:
    wheels = list(dist_dir.glob("*.whl"))
    if not wheels:
        raise FileNotFoundError(f"no wheel in {dist_dir}")
    return max(wheels, key=lambda p: p.stat().st_mtime)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m automation wheel_upload", description=__doc__.splitlines()[0])
    parser.add_argument("--env", default="dev", help="Target environment (default: dev)")
    args = parser.parse_args(argv)

    configure_logging(log_level="INFO", environment="local")
    dist_dir = PROJECT_ROOT / "dist"
    volume_path = Naming(args.env).volume_path("wheels")
    gateway = connect()

    clean_dist(dist_dir)
    log.info("purging_volume", volume=volume_path)
    gateway.volume_management.purge_volume(Path(volume_path))

    build_wheel(PROJECT_ROOT)
    latest_wheel = get_latest_wheel(dist_dir)
    dest_path = Path(f"{volume_path}/{latest_wheel.name}")

    log.info("uploading_wheel", destination=dest_path.as_posix())
    gateway.volume_management.upload_file_to_volume(src_path=latest_wheel, dest_path=dest_path)
    log.info("wheel_uploaded", destination=dest_path.as_posix())
