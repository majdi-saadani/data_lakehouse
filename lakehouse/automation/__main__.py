import shutil
import subprocess
from pathlib import Path
from sensor_lakehouse.framework.databricks_apis.databricks_rest_api_gateway import DatabricksRESTAPIGateway
from sensor_lakehouse.framework.logging import configure_logging, get_logger



configure_logging(log_level="INFO", environment="local")
log = get_logger(__name__)

def find_project_root(marker: str = "pyproject.toml") -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / marker).exists():
            return parent
    raise FileNotFoundError(f"Impossible de trouver {marker} en remontant depuis {current}")



PROJECT_ROOT = find_project_root()
DIST_DIR = PROJECT_ROOT / "dist"
VOLUME_PATH = "/Volumes/energy_data/ops/wheels"
CONFIG_PATH = PROJECT_ROOT / ".databricks_account_conf.yaml"


def clean_dist():
    log.info("Cleaning dist folder")
    shutil.rmtree(DIST_DIR, ignore_errors=True)


def bump_version():
    subprocess.run(["poetry", "version", "patch"], check=True, cwd=PROJECT_ROOT, capture_output=True)


def build_wheel():
    log.info("Building wheel")
    bump_version()
    subprocess.run(["poetry", "build"], check=True, cwd=PROJECT_ROOT, capture_output=True)


def get_latest_wheel(dist_dir: Path = DIST_DIR) -> Path:
    wheels = list(dist_dir.glob("*.whl"))
    return max(wheels, key=lambda p: p.stat().st_mtime)


def main():
    log.info("Cleaning local wheel repo", dist_dir=str(DIST_DIR))
    clean_dist()

    gateway = DatabricksRESTAPIGateway(config_path=CONFIG_PATH)

    log.info("Purging volume wheels destination")
    gateway.volume_management.purge_volume(Path(VOLUME_PATH))

    build_wheel()

    latest_wheel = get_latest_wheel()
    dest_path = Path(f"{VOLUME_PATH}/{latest_wheel.name}")

    log.info(f"Uploading wheel to {dest_path}")
    gateway.volume_management.upload_file_to_volume(src_path=latest_wheel, dest_path=dest_path)

    log.info(f"Wheel uploaded successfully {dest_path}", )


if __name__ == "__main__":
    main()