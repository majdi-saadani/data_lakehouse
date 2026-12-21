"""Unity Catalog names: one technical catalog, one catalog per domain."""

import pytest

from data_lakehouse.framework.naming import Naming, split_event_type

DEV = Naming("dev")


def test_catalogs():
    assert DEV.technical_catalog == "lakehouse_dev"
    assert DEV.domain_catalog("energy") == "energy_dev"


def test_raw_and_ops_tables_live_in_the_technical_catalog():
    assert DEV.raw_table("kinesis_events") == "lakehouse_dev.raw.kinesis_events"
    assert DEV.rejected_events_table == "lakehouse_dev.ops.rejected_events"


@pytest.mark.parametrize("event_type, table", [
    ("energy.contract.user", "energy_dev.refined.contract_user_events"),
    ("energy.measurement", "energy_dev.refined.measurement_events"),
    ("mobility.train.position", "mobility_dev.refined.train_position_events"),
])
def test_event_table_drops_the_domain_and_replaces_dots(event_type, table):
    assert DEV.event_table(event_type) == table


def test_refined_tables_and_views_live_in_the_domain_catalog():
    assert DEV.refined_table("energy", "contract_user") == "energy_dev.refined.contract_user"
    assert DEV.exposed_view("mobility", "punctuality_by_route") == "mobility_dev.exposed.punctuality_by_route"


def test_volume_checkpoint_and_schema_paths():
    assert DEV.volume_path("wheels") == "/Volumes/lakehouse_dev/ops/wheels"
    assert DEV.checkpoint_path("raw", "IngestionKinesisFlow", "kinesis_events") == \
        "/Volumes/lakehouse_dev/ops/checkpoints/raw/IngestionKinesisFlow/kinesis_events"
    assert DEV.schema_location("IngestionAutoloaderFlow", "autoloader_events") == \
        "/Volumes/lakehouse_dev/ops/schemas/IngestionAutoloaderFlow/autoloader_events"


def test_split_event_type():
    assert split_event_type("energy.contract.user") == ("energy", "contract_user")


@pytest.mark.parametrize("build", [
    lambda: Naming("Dev"),
    lambda: Naming("dev-1"),
    lambda: DEV.volume_path("tmp"),
    lambda: DEV.raw_table("Kinesis-Events"),
    lambda: DEV.domain_catalog("energy; DROP"),
    lambda: split_event_type("measurement"),
    lambda: split_event_type("Energy.Measurement"),
])
def test_invalid_names_are_refused(build):
    with pytest.raises(ValueError):
        build()
