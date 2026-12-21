"""The contracts against real events: data/events_sample.jsonl, produced by data-control-plane.

Regenerate the sample after a change of the events there (see README.md); these tests then show which
contract no longer matches.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from data_lakehouse.contracts import EventRegistry

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "events_sample.jsonl"
REGISTRY = EventRegistry.default()
EVENTS = [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines() if line.strip()]
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def type_errors(value: Any, spec: Any, path: str) -> list[str]:
    """Differences between a JSON value and its contract type (null is always allowed)."""
    if value is None:
        return []
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            return [f"{path}: expected an object"]
        errors = [f"{path}.{name}: not in the contract" for name in value.keys() - spec.keys()]
        errors += [f"{path}.{name}: missing from the event" for name in spec.keys() - value.keys()]
        for name in value.keys() & spec.keys():
            errors += type_errors(value[name], spec[name], f"{path}.{name}")
        return errors
    if isinstance(spec, list):
        if not isinstance(value, list):
            return [f"{path}: expected a list"]
        return [error for i, item in enumerate(value) for error in type_errors(item, spec[0], f"{path}[{i}]")]
    valid = {
        "string": isinstance(value, str),
        "long": isinstance(value, int) and not isinstance(value, bool),
        "double": isinstance(value, (int, float)) and not isinstance(value, bool),
        "boolean": isinstance(value, bool),
        "date": isinstance(value, str) and bool(DATE.match(value)),
        "timestamp": isinstance(value, str) and bool(TIMESTAMP.match(value)),
    }[spec]
    return [] if valid else [f"{path}: {value!r} is not a {spec}"]


def test_the_sample_covers_every_contract_and_nothing_else():
    sample_types = {event["type"] for event in EVENTS}

    assert sample_types == {event_type.type for event_type in REGISTRY.event_types()}


def test_every_envelope_matches_the_envelope_contract():
    for event in EVENTS:
        assert set(event) == set(REGISTRY.envelope_fields)
        assert TIMESTAMP.match(event["emitted_at"])


@pytest.mark.parametrize("event_type", [event_type.type for event_type in REGISTRY.event_types()])
def test_every_event_matches_its_contract(event_type):
    contract = REGISTRY.get(event_type)
    events = [event for event in EVENTS if event["type"] == event_type]

    errors = [error for event in events for error in type_errors(event["data"], contract.fields, "data")]

    assert errors == []


def test_fact_keys_are_unique_and_dimension_keys_are_filled():
    for contract in REGISTRY.event_types():
        keys = [event["data"][contract.key] for event in EVENTS if event["type"] == contract.type]
        assert all(keys), contract.type
        if not contract.is_dimension:
            assert len(keys) == len(set(keys)), contract.type
