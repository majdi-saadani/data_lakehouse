"""Deploy the Asset Bundle (schemas, Volumes, jobs, notebooks): python -m automation bundle_deploy [--target dev].

Runs `databricks bundle validate`, then `databricks bundle deploy`, from the repository root. Needs the
Databricks CLI: https://docs.databricks.com/aws/en/dev-tools/cli/install

The CLI authenticates with the host and token of .auth_databricks.yaml, given as environment variables to the
CLI process only. ~/.databrickscfg is not read, so a profile of another workspace is never used.
"""

import argparse
import os
import shutil
import subprocess

from automation.helpers.databricks_connection import AUTH_FILE, PROJECT_ROOT, read_auth
from data_lakehouse.framework.logging import configure_logging, get_logger

log = get_logger(__name__)

# A config file that does not exist: the CLI then reads no profile of ~/.databrickscfg.
NO_CONFIG_FILE = PROJECT_ROOT / ".databricks" / "no_config_file"


def cli_environment(auth: dict[str, str]) -> dict[str, str]:
    """The current environment without any DATABRICKS_* variable, plus the host and token of the auth file."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("DATABRICKS_")}
    env.update(DATABRICKS_HOST=auth["host"], DATABRICKS_TOKEN=auth["token"], DATABRICKS_CONFIG_FILE=str(NO_CONFIG_FILE))
    return env


def run_bundle(command: str, target: str, env: dict[str, str]) -> None:
    """databricks bundle <command> --target <target>. The CLI prints its own output; stops on its first error."""
    cli = shutil.which("databricks")
    if cli is None:
        raise FileNotFoundError("Databricks CLI not found in PATH. Install it "
                                "(https://docs.databricks.com/aws/en/dev-tools/cli/install); if it was just installed, "
                                "open a new terminal (an IDE terminal needs the IDE restarted)")
    log.info("bundle_command", command=command, target=target)
    result = subprocess.run([cli, "bundle", command, "--target", target], cwd=PROJECT_ROOT, env=env)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m automation bundle_deploy", description=__doc__.splitlines()[0])
    parser.add_argument("--target", default="dev", help="Target of databricks.yml (default: dev)")
    parser.add_argument("--validate-only", action="store_true", help="Check the bundle, deploy nothing")
    args = parser.parse_args(argv)

    configure_logging(log_level="INFO", environment="local")
    env = cli_environment(read_auth(AUTH_FILE))

    run_bundle("validate", args.target, env)
    if not args.validate_only:
        run_bundle("deploy", args.target, env)
    log.info("bundle_done", target=args.target, deployed=not args.validate_only)
