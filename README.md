# data_lakehouse

PySpark flows of the data platform, run on Databricks (Free Edition, serverless) in three layers:

| Layer | What it does | Unity Catalog |
|---|---|---|
| raw | Reads a source (the Kinesis stream of data-control-plane, or files with Auto Loader) and appends the records as received | `lakehouse_<env>.raw` |
| refined | Routes every event to the table of its type, then one flow per table applies its transformation | `<domain>_<env>.refined` |
| exposed | Datamart views (aggregations, filters) on the refined tables | `<domain>_<env>.exposed` |

The events, the Kinesis stream and the pipelines that run these jobs belong to the sibling repository
**data-control-plane**.

## Project structure

```
data_lakehouse/                  # the package shipped in the wheel
  framework/                     # technical building blocks, no business logic
    flow.py                      #   Flow: declared parameters, naming, lazy SparkSession, run()
    flow_launcher.py             #   launch(FlowClass): notebook widgets -> parameters -> run
    transformation.py            #   Transformation: DataFrames in, DataFrame out, optional SQL steps
    naming.py                    #   every catalog, table, Volume and checkpoint name
    dbutils_gateway.py           #   the only access to dbutils (widgets, secrets)
    logging.py                   #   structlog
    databricks_apis/             #   REST gateway (Volumes), used by automation only
  flows/raw|refined|exposed/     # one flow = one class = one file
  transformations/refined/       # one transformation per refined table
  automation/                    # local tool: build the wheel and push it to the wheels Volume
config.example/                  # template of config/ (git-ignored): Databricks host + token for automation
data/                            # sample events
tests/                           # mirrors data_lakehouse/, pure Python (no Spark, no Databricks)
```

Coming next: `contracts/` (one YAML file per event type), the flows of each layer, `notebooks/`
(one per job task) and the Asset Bundle (`databricks.yml`, `resources/`: one job per layer).

## Setup

```bash
poetry install                       # Python >= 3.12, environment in .venv/
cp -r config.example config          # then fill in config/dev.yaml (never committed)
poetry run pytest                    # unit tests, no Spark session, no Databricks call
```

## Deploy the wheel

```bash
poetry run python -m data_lakehouse.automation --env dev
```

Cleans `dist/`, purges the Volume `/Volumes/lakehouse_dev/ops/wheels`, bumps the patch version, builds
the wheel and uploads it: the Volume always holds exactly one wheel, the one the notebooks install.
