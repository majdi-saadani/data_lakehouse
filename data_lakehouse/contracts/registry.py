"""EventRegistry: the event types of data-control-plane, one YAML file per type (contracts/<domain>/<table>.yaml).

A contract file:

    type: energy.contract.user     # must match its path: contracts/energy/contract_user.yaml
    kind: dimension                # dimension: one refined row per key, latest emitted_at wins
                                   # fact: one refined row per event_id (key must be event_id)
    key: contract_id               # MERGE key of the refined table
    description: ...
    fields:                        # the fields of the envelope's `data`
      event_id: string
      start_date: date
      measurements:                # a mapping is a struct
        power_kw: double

Field types: string, long, double, boolean, date, timestamp; a mapping is a struct, a one-item list an array.
Every field is nullable. A contract mirrors the Pydantic model of data-control-plane: never rename a field.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from data_lakehouse.framework.naming import split_event_type

if TYPE_CHECKING:
    from pyspark.sql.types import DataType, StructType

CONTRACTS_DIR = Path(__file__).parent
ENVELOPE_FILE = "envelope.yaml"
SIMPLE_TYPES = ("string", "long", "double", "boolean", "date", "timestamp")
KINDS = ("dimension", "fact")
FACT_KEY = "event_id"
REQUIRED_FIELDS = ("event_id", "timestamp")
CONTRACT_KEYS = {"type", "kind", "key", "description", "fields"}


class ContractError(ValueError):
    """An invalid contract file: raised when the registry loads, so it fails before any data is read."""


@dataclass(frozen=True)
class EventType:
    type: str                          # energy.contract.user
    domain: str                        # energy
    table: str                         # contract_user (refined tables: contract_user_events, contract_user)
    kind: str                          # dimension | fact
    key: str                           # MERGE key of the refined table
    fields: dict[str, Any] = field(repr=False)
    description: str = ""

    @property
    def is_dimension(self) -> bool:
        return self.kind == "dimension"

    def spark_schema(self) -> StructType:
        """Schema of `data` for from_json (every field nullable)."""
        return to_spark_schema(self.fields)


class EventRegistry:
    def __init__(self, event_types: dict[str, EventType], envelope_fields: dict[str, Any]) -> None:
        self._event_types = event_types
        self.envelope_fields = envelope_fields

    @classmethod
    def load(cls, directory: Path = CONTRACTS_DIR) -> EventRegistry:
        envelope_file = directory / ENVELOPE_FILE
        envelope = _read_yaml(envelope_file)
        _check_fields(envelope.get("fields"), envelope_file)
        event_types: dict[str, EventType] = {}
        for path in sorted(directory.glob("*/*.yaml")):
            event_type = _parse_contract(path)
            event_types[event_type.type] = event_type
        if not event_types:
            raise ContractError(f"no contract (<domain>/<type>.yaml) found in {directory}")
        return cls(event_types, envelope["fields"])

    @classmethod
    @lru_cache(maxsize=1)
    def default(cls) -> EventRegistry:
        """The contracts shipped in the package, loaded once per process."""
        return cls.load(CONTRACTS_DIR)

    def __contains__(self, event_type: str) -> bool:
        return event_type in self._event_types

    def get(self, event_type: str) -> EventType:
        try:
            return self._event_types[event_type]
        except KeyError:
            raise ContractError(f"unknown event type '{event_type}'") from None

    def event_types(self) -> list[EventType]:
        return [self._event_types[name] for name in sorted(self._event_types)]

    def domains(self) -> list[str]:
        return sorted({event_type.domain for event_type in self._event_types.values()})

    def of_domain(self, domain: str) -> list[EventType]:
        return [event_type for event_type in self.event_types() if event_type.domain == domain]

    def envelope_schema(self) -> StructType:
        return to_spark_schema(self.envelope_fields)


def to_spark_schema(fields: dict[str, Any]) -> StructType:
    from pyspark.sql.types import StructField, StructType

    return StructType([StructField(name, _spark_type(spec), nullable=True) for name, spec in fields.items()])


def _spark_type(spec: Any) -> DataType:
    from pyspark.sql import types

    if isinstance(spec, dict):
        return to_spark_schema(spec)
    if isinstance(spec, list):
        return types.ArrayType(_spark_type(spec[0]), containsNull=True)
    return {
        "string": types.StringType(),
        "long": types.LongType(),
        "double": types.DoubleType(),
        "boolean": types.BooleanType(),
        "date": types.DateType(),
        "timestamp": types.TimestampType(),
    }[spec]


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ContractError(f"{path}: {exc}") from exc
    if not isinstance(content, dict):
        raise ContractError(f"{path}: expected a mapping")
    return content


def _parse_contract(path: Path) -> EventType:
    content = _read_yaml(path)
    unknown = sorted(content.keys() - CONTRACT_KEYS)
    if unknown:
        raise ContractError(f"{path}: unknown key(s) {', '.join(unknown)}")
    try:
        domain, table = split_event_type(str(content.get("type", "")))
    except ValueError as exc:
        raise ContractError(f"{path}: {exc}") from None
    if (domain, table) != (path.parent.name, path.stem):
        raise ContractError(f"{path}: type '{content['type']}' must live in {domain}/{table}.yaml")
    kind, key, fields = content.get("kind"), content.get("key"), content.get("fields")
    if kind not in KINDS:
        raise ContractError(f"{path}: kind must be one of {', '.join(KINDS)}")
    _check_fields(fields, path)
    missing = [name for name in REQUIRED_FIELDS if name not in fields]
    if missing:
        raise ContractError(f"{path}: missing field(s) {', '.join(missing)}")
    if key not in fields:
        raise ContractError(f"{path}: key '{key}' is not a field")
    if kind == "fact" and key != FACT_KEY:
        raise ContractError(f"{path}: the key of a fact is {FACT_KEY}")
    return EventType(type=content["type"], domain=domain, table=table, kind=kind, key=key, fields=fields,
                     description=content.get("description") or "")


def _check_fields(fields: Any, path: Path, prefix: str = "") -> None:
    if not isinstance(fields, dict) or not fields:
        raise ContractError(f"{path}: `{prefix or 'fields'}` must be a non-empty mapping")
    for name, spec in fields.items():
        _check_type(spec, path, f"{prefix}{name}")


def _check_type(spec: Any, path: Path, name: str) -> None:
    if isinstance(spec, dict):
        _check_fields(spec, path, prefix=f"{name}.")
    elif isinstance(spec, list):
        if len(spec) != 1:
            raise ContractError(f"{path}: array field '{name}' needs exactly one item type")
        _check_type(spec[0], path, f"{name}[]")
    elif spec not in SIMPLE_TYPES:
        raise ContractError(f"{path}: field '{name}' has type '{spec}', expected one of {', '.join(SIMPLE_TYPES)}")
