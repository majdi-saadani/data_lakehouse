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
  flows/                         # one flow = one class = one file
    raw/                         #   IngestionKinesisFlow, IngestionAutoloaderFlow (base: RawIngestionFlow)
    refined/  exposed/           #   coming next
  transformations/refined/       # one transformation per refined table
  automation/                    # local tool: build the wheel and push it to the wheels Volume
notebooks/raw/                   # one launcher notebook per job task (installs the wheel, launch(FlowClass))
databricks.yml                   # Asset Bundle: target dev, variables
resources/                       # unity_catalog.yml (schemas, Volumes) + one *.job.yml per job
config.example/                  # template of config/ (git-ignored): Databricks host + token for automation
data/events_sample.jsonl         # real envelopes of the 20 event types, produced by data-control-plane
tests/                           # mirrors data_lakehouse/ (+ tests/bundle), pure Python (no Spark, no Databricks)
```

Jobs so far: `lakehouse_raw_ingestion_kinesis` (stream → `lakehouse_dev.raw.kinesis_events`) and
`lakehouse_raw_ingestion_autoloader` (files of `/Volumes/lakehouse_dev/ops/landing/events` →
`lakehouse_dev.raw.autoloader_events`). Coming next: the refined and exposed layers.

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

## Deploy (dev)

Once: install the [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install), log in with
`databricks auth login --host <workspace URL> --profile data-lakehouse-dev`, and create the catalogs
`lakehouse_dev`, `energy_dev`, `mobility_dev` (SQL editor: `CREATE CATALOG IF NOT EXISTS ...`).
For the Kinesis job: secret scope `aws-kinesis` with `aws_access_key_id` / `aws_secret_access_key` of the
IAM user `energy-lakehouse-reader-dev` (data-control-plane, `docs/deployment.md` § 2.1).

```bash
databricks bundle validate -t dev
databricks bundle deploy -t dev                              # schemas, Volumes, jobs, notebooks
poetry run python -m data_lakehouse.automation --env dev     # the wheel (needs the wheels Volume: deploy first)
```

`automation` cleans `dist/`, purges `/Volumes/lakehouse_dev/ops/wheels`, bumps the patch version, builds
the wheel and uploads it: the Volume always holds exactly one wheel, the one the notebooks install.
A code change only needs `automation`; a change of `resources/`, `notebooks/` or `databricks.yml` needs
`bundle deploy`.

Run the raw jobs:

```bash
databricks bundle run raw_ingestion_kinesis -t dev
# or, without Kinesis: copy the sample to the landing Volume and run Auto Loader
databricks fs cp data/events_sample.jsonl dbfs:/Volumes/lakehouse_dev/ops/landing/events/events_sample.jsonl
databricks bundle run raw_ingestion_autoloader -t dev
```

When the stream of data-control-plane is recreated (`terraform destroy` then `apply`), delete the Kinesis
checkpoint before the next run, otherwise the job looks for positions of the old stream:

```bash
databricks fs rm -r dbfs:/Volumes/lakehouse_dev/ops/checkpoints/raw/IngestionKinesisFlow
```
