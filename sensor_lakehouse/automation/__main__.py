import shutil
import subprocess
from pathlib import Path
from time import sleep

from sensor_lakehouse.framework.databricks_apis.databricks_rest_api_gateway import DatabricksRESTAPIGateway



def find_project_root(marker: str = "pyproject.toml") -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / marker).exists():
            return parent
    raise FileNotFoundError(f"Impossible de trouver {marker} en remontant depuis {current}")


PROJECT_ROOT = find_project_root()

DIST_DIR = PROJECT_ROOT / "dist"
print(DIST_DIR)
VOLUME_PATH = "/Volumes/energy_data/ops/wheels"
CONFIG_PATH = PROJECT_ROOT / ".databricks_account_conf.yaml"


def clean_dist():
    shutil.rmtree(DIST_DIR, ignore_errors=True)


def bump_version():
    subprocess.run(["poetry", "version", "patch"], check=True)


def build_wheel():
    subprocess.run(["poetry", "build"], check=True)


def get_latest_wheel(dist_dir: Path = DIST_DIR) -> Path:
    wheels = list(dist_dir.glob("*.whl"))
    return max(wheels, key=lambda p: p.stat().st_mtime)


def main():
    clean_dist()
    bump_version()
    build_wheel()

    sleep(10)
    latest_wheel = get_latest_wheel()
    dest_path = Path(f"{VOLUME_PATH}/{latest_wheel.name}")

    gateway = DatabricksRESTAPIGateway(config_path=CONFIG_PATH)
    gateway.files.upload_file(src_path=latest_wheel, dest_path=dest_path)

    print(f"Wheel uploadé : {dest_path}")


if __name__ == "__main__":
    main()