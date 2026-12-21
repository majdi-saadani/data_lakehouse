"""Raw flows: parameters, target table and checkpoint (built without Spark; reading is checked on Databricks)."""

import pytest

from data_lakehouse.flows.raw.ingestion_autoloader_flow import IngestionAutoloaderFlow
from data_lakehouse.flows.raw.ingestion_kinesis_flow import IngestionKinesisFlow
from data_lakehouse.flows.raw.raw_ingestion_flow import RAW_COLUMNS


def test_kinesis_flow_defaults_target_and_checkpoint():
    flow = IngestionKinesisFlow({"env": "dev", "stream_name": "energy-sensor-events-dev"})

    assert flow.parameters["region"] == "eu-west-1"
    assert flow.parameters["aws_secret_scope"] == "aws-kinesis"
    assert flow.target_table == "lakehouse_dev.raw.kinesis_events"
    assert flow.checkpoint_path("kinesis_events") == \
        "/Volumes/lakehouse_dev/ops/checkpoints/raw/IngestionKinesisFlow/kinesis_events"


def test_autoloader_flow_defaults_and_target():
    flow = IngestionAutoloaderFlow({"env": "dev", "source_path": "/Volumes/lakehouse_dev/ops/landing/events"})

    assert flow.parameters["file_format"] == "text"
    assert flow.target_table == "lakehouse_dev.raw.autoloader_events"


@pytest.mark.parametrize("flow_class, parameters, message", [
    (IngestionKinesisFlow, {"stream_name": "s", "initial_position": "now"}, "initial_position must be one of"),
    (IngestionKinesisFlow, {"stream_name": "s", "target_table": "Kinesis-Events"}, "invalid raw table name"),
    (IngestionKinesisFlow, {}, "missing required parameter(s) stream_name"),
    (IngestionAutoloaderFlow, {"source_path": "/x", "file_format": "parquet"}, "file_format must be one of"),
    (IngestionAutoloaderFlow, {}, "missing required parameter(s) source_path"),
])
def test_invalid_parameters_are_refused_before_reading(flow_class, parameters, message):
    with pytest.raises(ValueError) as excinfo:
        flow_class({"env": "dev", **parameters})
    assert message in str(excinfo.value)


def test_both_raw_tables_share_the_same_columns():
    names = [name for name, _ in RAW_COLUMNS]

    assert names[:3] == ["value", "_source", "_ingested_at"]
    assert len(names) == len(set(names))
    assert {"_partition_key", "_sequence_number", "_shard_id", "_arrival_time", "_source_file"} <= set(names)
