"""Local automation, run from the repository root: python -m automation <module> [options].

How to:
    python -m automation --help                     list the modules
    python -m automation <module> --help            options of one module

    python -m automation bundle_deploy              validate and deploy the Asset Bundle (target dev: jobs, notebooks...)
    python -m automation bundle_deploy --validate-only   only validate the bundle
    python -m automation wheel_upload --env dev     build the wheel and push it to the wheels Volume
    python -m automation scope_upload               push .scope_definition.yaml to the secret scopes, then check them
    python -m automation scope_upload --check-only  only compare .scope_definition.yaml with Databricks

Every module reads the Databricks host and token from .auth_databricks.yaml (repository root, git-ignored).
First deployment: bundle_deploy (it creates the wheels Volume), then wheel_upload, then scope_upload.

Add a module: a file in automation/modules/ with a main(argv) function, then one line in MODULES (automation/__main__.py).
"""

import argparse
import sys

from automation.modules import bundle_deploy, scope_upload, wheel_upload

# Name typed on the command line -> main(argv) function of the module (not called here: no parentheses).
MODULES = {
    "bundle_deploy": bundle_deploy.main,
    "wheel_upload": wheel_upload.main,
    "scope_upload": scope_upload.main,
}


def main(argv: list[str] | None = None) -> None:
    # Example: python -m automation scope_upload --check-only  ->  argv = ["scope_upload", "--check-only"]
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="python -m automation", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("module", choices=MODULES, help="the automation module to run")

    # Only the first argument picks the module: module = "scope_upload" (unknown name -> error and usage).
    module = parser.parse_args(argv[:1]).module

    # The rest goes to the module, which reads its own options: scope_upload.main(["--check-only"]).
    run_module = MODULES[module]
    run_module(argv[1:])


if __name__ == "__main__":
    main()
