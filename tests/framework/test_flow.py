"""Flow base class: declared parameters, naming, lazy SparkSession."""

import pytest

from data_lakehouse.framework.flow import Flow, Parameter


class IngestionTestFlow(Flow):
    LAYER = "raw"
    PARAMETERS = (
        Parameter("stream_name"),
        Parameter("target_table", default="kinesis_events"),
    )


def test_defaults_fill_the_missing_optional_parameters():
    flow = IngestionTestFlow({"env": "dev", "stream_name": "energy-sensor-events-dev"})

    assert flow.parameters == {"env": "dev", "log_level": "INFO",
                               "stream_name": "energy-sensor-events-dev", "target_table": "kinesis_events"}


@pytest.mark.parametrize("given, message", [
    ({"env": "dev"}, "missing required parameter(s) stream_name"),
    ({"env": "dev", "stream_name": ""}, "missing required parameter(s) stream_name"),
    ({"stream_name": "s"}, "missing required parameter(s) env"),
    ({"env": "dev", "stream_name": "s", "streamName": "s"}, "unknown parameter(s) streamName"),
])
def test_unknown_or_missing_parameters_are_refused(given, message):
    with pytest.raises(ValueError, match=message.replace("(", r"\(").replace(")", r"\)")):
        IngestionTestFlow(given)


def test_naming_and_checkpoint_come_from_env_layer_and_class_name():
    flow = IngestionTestFlow({"env": "dev", "stream_name": "s"})

    assert flow.naming.technical_catalog == "lakehouse_dev"
    assert flow.checkpoint_path("kinesis_events") == \
        "/Volumes/lakehouse_dev/ops/checkpoints/raw/IngestionTestFlow/kinesis_events"


def test_no_spark_session_until_used():
    flow = IngestionTestFlow({"env": "dev", "stream_name": "s"})

    assert flow._spark is None


def test_run_must_be_implemented():
    with pytest.raises(NotImplementedError):
        IngestionTestFlow({"env": "dev", "stream_name": "s"}).run()
