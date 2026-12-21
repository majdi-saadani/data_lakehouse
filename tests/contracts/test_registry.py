"""EventRegistry: loading, lookups, Spark schemas, and the errors of an invalid contract file."""

import pytest
from pyspark.sql import types

from data_lakehouse.contracts import ContractError, EventRegistry

REGISTRY = EventRegistry.default()

CONTRACT = """
type: shop.order.placed
kind: fact
key: event_id
fields:
  event_id: string
  timestamp: timestamp
  order_id: string
  lines:
    - {sku: string, quantity: long}
"""


def test_the_shipped_contracts_cover_both_domains():
    assert REGISTRY.domains() == ["energy", "mobility"]
    assert len(REGISTRY.of_domain("energy")) == len(REGISTRY.of_domain("mobility")) == 10
    assert "energy.contract.user" in REGISTRY


def test_an_event_type_knows_its_table_kind_and_key():
    contract = REGISTRY.get("energy.contract.user")

    assert (contract.domain, contract.table, contract.kind, contract.key) == \
        ("energy", "contract_user", "dimension", "contract_id")
    assert contract.is_dimension


def test_unknown_event_type():
    with pytest.raises(ContractError, match="unknown event type 'energy.nope'"):
        REGISTRY.get("energy.nope")


def test_spark_schema_with_nested_struct_and_typed_fields():
    schema = REGISTRY.get("energy.measurement").spark_schema()

    assert schema["timestamp"].dataType == types.TimestampType()
    assert schema["measurements"].dataType["power_kw"].dataType == types.DoubleType()
    assert all(field.nullable for field in schema.fields)
    assert REGISTRY.get("energy.contract.user").spark_schema()["start_date"].dataType == types.DateType()


def test_envelope_keeps_data_as_text():
    assert REGISTRY.envelope_schema().simpleString() == \
        "struct<call_id:string,type:string,emitted_at:timestamp,data:string>"


def write_contracts(tmp_path, content: str, relative_path: str = "shop/order_placed.yaml"):
    (tmp_path / "envelope.yaml").write_text("fields: {call_id: string, type: string, emitted_at: timestamp, "
                                            "data: string}", encoding="utf-8")
    path = tmp_path / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return tmp_path


def test_arrays_are_supported(tmp_path):
    registry = EventRegistry.load(write_contracts(tmp_path, CONTRACT))

    lines = registry.get("shop.order.placed").spark_schema()["lines"].dataType

    assert lines == types.ArrayType(types.StructType([
        types.StructField("sku", types.StringType()), types.StructField("quantity", types.LongType())]))


@pytest.mark.parametrize("content, path, message", [
    (CONTRACT, "shop/order.yaml", "must live in shop/order_placed.yaml"),
    (CONTRACT.replace("kind: fact", "kind: event"), None, "kind must be one of"),
    (CONTRACT.replace("key: event_id", "key: order_id"), None, "the key of a fact is event_id"),
    (CONTRACT.replace("key: event_id", "key: customer_id"), None, "key 'customer_id' is not a field"),
    (CONTRACT.replace("order_id: string", "order_id: varchar"), None, "field 'order_id' has type 'varchar'"),
    (CONTRACT.replace("  timestamp: timestamp\n", ""), None, "missing field(s) timestamp"),
    (CONTRACT + "owner: data-team\n", None, "unknown key(s) owner"),
])
def test_invalid_contracts_fail_when_the_registry_loads(tmp_path, content, path, message):
    directory = write_contracts(tmp_path, content, path or "shop/order_placed.yaml")

    with pytest.raises(ContractError) as excinfo:
        EventRegistry.load(directory)
    assert message in str(excinfo.value)
