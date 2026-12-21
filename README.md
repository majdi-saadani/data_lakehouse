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
  contracts/                     # the data contract with data-control-plane
    registry.py                  #   EventRegistry: loads the YAML files, gives the Spark schema of a type
    envelope.yaml                #   {call_id, type, emitted_at, data}
    energy/  mobility/           #   one YAML file per event type: kind, key, fields of data
  flows/raw|refined|exposed/     # one flow = one class = one file
  transformations/refined/       # one transformation per refined table
  automation/                    # local tool: build the wheel and push it to the wheels Volume
config.example/                  # template of config/ (git-ignored): Databricks host + token for automation
data/events_sample.jsonl         # real envelopes of the 20 event types, produced by data-control-plane
tests/                           # mirrors data_lakehouse/, pure Python (no Spark, no Databricks)
```

Coming next: the flows of each layer, `notebooks/` (one per job task) and the Asset Bundle
(`databricks.yml`, `resources/`: one job per layer).

## Contracts and sample events

Each event type of data-control-plane has a contract `data_lakehouse/contracts/<domain>/<table>.yaml`
(format in `contracts/registry.py`): `kind` (dimension or fact), `key` (MERGE key of its refined table)
and the fields of `data` with their type. `tests/contracts/` checks every contract against
`data/events_sample.jsonl`. After a change of the events in data-control-plane, regenerate the sample
from that repository (`--dry-run` prints the envelopes, nothing is published; outages are rare, hence
the extra call):

```bash
cd ../data-control-plane
export PYTHONPATH=src PYTHONUTF8=1
{ python -m data_control_plane.cli --domain energy --count 3 --seed 42 --dry-run
  python -m data_control_plane.cli --domain energy --count 100 --seed 42 --types energy.outage.reported --dry-run
  python -m data_control_plane.cli --domain mobility --count 3 --seed 42 --dry-run
} > ../data_lakehouse/data/events_sample.jsonl
```

Then update the contracts until `poetry run pytest tests/contracts` passes.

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
