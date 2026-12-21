"""The bundle stays consistent with the code: every job task runs an existing launcher notebook, the notebook
launches an existing flow, and the job declares exactly the parameters of that flow."""

import ast
import importlib
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = yaml.safe_load((ROOT / "databricks.yml").read_text(encoding="utf-8"))
RESOURCE_FILES = sorted((ROOT / "resources").glob("*.yml"))
JOB_FILES = [path for path in RESOURCE_FILES if path.name.endswith(".job.yml")]
NOTEBOOKS = sorted((ROOT / "notebooks").rglob("*.py"))


def jobs() -> list[tuple[Path, str, dict]]:
    return [(path, key, job)
            for path in JOB_FILES
            for key, job in yaml.safe_load(path.read_text(encoding="utf-8"))["resources"]["jobs"].items()]


def notebook_tasks() -> list[tuple[str, Path, dict, dict]]:
    return [(job["name"], path, job, task)
            for path, _, job in jobs() for task in job["tasks"] if "notebook_task" in task]


def launched_flow(notebook: Path):
    """The flow class a notebook launches: `from <module> import <Class>` then `launch(<Class>)`."""
    tree = ast.parse(notebook.read_text(encoding="utf-8"))
    imports = {alias.asname or alias.name: node.module
               for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
               for alias in node.names}
    [call] = [node for node in ast.walk(tree)
              if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "launch"]
    class_name = call.args[0].id
    return getattr(importlib.import_module(imports[class_name]), class_name)


def test_every_job_name_starts_with_lakehouse_and_is_unique():
    names = [job["name"] for _, _, job in jobs()]

    assert names and all(name.startswith("lakehouse_") for name in names)
    assert len(names) == len(set(names))


@pytest.mark.parametrize("job_name, job_file, job, task", notebook_tasks(),
                         ids=[f"{name}/{task['task_key']}" for name, _, _, task in notebook_tasks()])
def test_a_task_runs_an_existing_notebook_whose_flow_matches_the_job_parameters(job_name, job_file, job, task):
    notebook = (job_file.parent / task["notebook_task"]["notebook_path"]).resolve()
    assert notebook.is_file(), notebook

    flow_class = launched_flow(notebook)
    job_parameters = {parameter["name"] for parameter in job.get("parameters", [])}
    task_parameters = set(task["notebook_task"].get("base_parameters", {}))

    assert job_parameters | task_parameters == {parameter.name for parameter in flow_class.declared_parameters()}


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda path: path.relative_to(ROOT).as_posix())
def test_notebooks_are_launchers_only(notebook):
    text = notebook.read_text(encoding="utf-8")

    assert text.startswith("# Databricks notebook source\n")
    assert text.count("launch(") == 1
    code = [line for line in text.splitlines() if line.strip() and not line.startswith("#")]
    assert all(re.match(r"(import |from |dbutils\.widgets\.|wheels|if |    raise |subprocess\.|launch\()", line)
               for line in code), code


def test_every_variable_used_is_declared_and_set_by_each_target():
    declared = BUNDLE["variables"]
    used = {name for path in RESOURCE_FILES for name in re.findall(r"\$\{var\.(\w+)\}", path.read_text(encoding="utf-8"))}

    assert used <= declared.keys()
    for target, settings in BUNDLE["targets"].items():
        given = settings.get("variables", {})
        missing = [name for name, spec in declared.items() if "default" not in spec and name not in given]
        assert missing == [], target
        assert settings.get("mode") != "development", "development mode prefixes the job names"
