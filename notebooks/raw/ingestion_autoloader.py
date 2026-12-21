# Databricks notebook source
# MAGIC %md
# MAGIC Raw layer: files of <source_path> (Auto Loader) -> lakehouse_<env>.raw.<target_table> (job lakehouse_raw_ingestion_autoloader).
# MAGIC
# MAGIC Launcher only: parameters come from the job (widgets), the code lives in the data_lakehouse wheel.

# COMMAND ----------

# Install the wheel pushed by `python -m data_lakehouse.automation`: the only wheel of the wheels Volume.
import glob
import subprocess
import sys

dbutils.widgets.text("env", "dev")
wheels = glob.glob(f"/Volumes/lakehouse_{dbutils.widgets.get('env')}/ops/wheels/data_lakehouse-*.whl")
if len(wheels) != 1:
    raise RuntimeError(f"expected one data_lakehouse wheel in the wheels Volume, found {wheels}")
subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", wheels[0]])

# COMMAND ----------

from data_lakehouse.flows.raw.ingestion_autoloader_flow import IngestionAutoloaderFlow
from data_lakehouse.framework.flow_launcher import launch

launch(IngestionAutoloaderFlow)
