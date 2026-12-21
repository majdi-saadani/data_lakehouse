"""launch(): widgets -> parameters -> run, with a fake dbutils."""

import pytest

from data_lakehouse.framework.dbutils_gateway import DbutilsGateway
from data_lakehouse.framework.flow import Flow, Parameter
from data_lakehouse.framework.flow_launcher import launch
from tests.fakes.dbutils import FakeDbutils


class RecordingFlow(Flow):
    LAYER = "raw"
    PARAMETERS = (
        Parameter("stream_name"),
        Parameter("aws_secret_scope", default="aws-kinesis"),
    )
    runs: list = []

    def run(self) -> None:
        RecordingFlow.runs.append((self.parameters, self.dbutils.secret(self.parameters["aws_secret_scope"],
                                                                        "aws_access_key_id")))


@pytest.fixture(autouse=True)
def reset_runs():
    RecordingFlow.runs = []


def gateway(**widgets: str) -> DbutilsGateway:
    return DbutilsGateway(FakeDbutils(widgets=widgets, secrets={("aws-kinesis", "aws_access_key_id"): "test-key"}))


def test_job_parameters_reach_the_flow_with_defaults_and_secrets():
    dbutils = gateway(env="dev", stream_name="energy-sensor-events-dev")

    launch(RecordingFlow, dbutils=dbutils)

    [(parameters, secret)] = RecordingFlow.runs
    assert parameters == {"env": "dev", "log_level": "INFO", "stream_name": "energy-sensor-events-dev",
                          "aws_secret_scope": "aws-kinesis"}
    assert secret == "test-key"


def test_a_widget_is_defined_for_every_declared_parameter():
    dbutils = gateway(env="dev", stream_name="s")

    launch(RecordingFlow, dbutils=dbutils)

    assert dbutils.dbutils.widgets.defined == {"env": "", "log_level": "INFO", "stream_name": "",
                                               "aws_secret_scope": "aws-kinesis"}


def test_overrides_win_over_widgets():
    launch(RecordingFlow, dbutils=gateway(env="dev", stream_name="from-widget"), stream_name="from-notebook")

    assert RecordingFlow.runs[0][0]["stream_name"] == "from-notebook"


def test_a_missing_required_parameter_stops_before_running():
    with pytest.raises(ValueError, match="stream_name"):
        launch(RecordingFlow, dbutils=gateway(env="dev"))

    assert RecordingFlow.runs == []
