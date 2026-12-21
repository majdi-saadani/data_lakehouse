"""Unity Catalog naming: the only place that builds catalog, table, volume and checkpoint names.

    lakehouse_<env>               technical catalog
        raw                       raw tables of both domains (records as received, append only)
        ops                       Volumes wheels, checkpoints, schemas, landing; table rejected_events
    <domain>_<env>                one catalog per domain (energy_dev, mobility_dev)
        refined                   <type>_events (written by the dispatch) and <type> (transformed)
        exposed                   datamart views

Catalogs are created once by hand; schemas and Volumes are declared in resources/unity_catalog.yml.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TECHNICAL_CATALOG = "lakehouse"
RAW_SCHEMA = "raw"
OPS_SCHEMA = "ops"
REFINED_SCHEMA = "refined"
EXPOSED_SCHEMA = "exposed"
OPS_VOLUMES = ("wheels", "checkpoints", "schemas", "landing")
REJECTED_EVENTS_TABLE = "rejected_events"
EVENTS_TABLE_SUFFIX = "_events"

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")


def split_event_type(event_type: str) -> tuple[str, str]:
    """Domain and table name of an event type: `energy.contract.user` -> ("energy", "contract_user")."""
    domain, _, rest = event_type.partition(".")
    table = rest.replace(".", "_")
    if not _IDENTIFIER.match(domain) or not _IDENTIFIER.match(table):
        raise ValueError(f"invalid event type '{event_type}': expected <domain>.<name>[.<name>...] in lower case")
    return domain, table


@dataclass(frozen=True)
class Naming:
    """Names of one environment (`env` job parameter: dev, prod...)."""

    env: str

    def __post_init__(self) -> None:
        if not re.match(r"^[a-z][a-z0-9]*$", self.env):
            raise ValueError(f"invalid env '{self.env}': lower-case letters and digits only")

    # ------------------------------------------------------------------ catalogs

    @property
    def technical_catalog(self) -> str:
        return f"{TECHNICAL_CATALOG}_{self.env}"

    def domain_catalog(self, domain: str) -> str:
        _check_identifier(domain, "domain")
        return f"{domain}_{self.env}"

    # ------------------------------------------------------------------ tables and views

    def raw_table(self, table: str) -> str:
        _check_identifier(table, "raw table")
        return f"{self.technical_catalog}.{RAW_SCHEMA}.{table}"

    @property
    def rejected_events_table(self) -> str:
        return f"{self.technical_catalog}.{OPS_SCHEMA}.{REJECTED_EVENTS_TABLE}"

    def event_table(self, event_type: str) -> str:
        """Table the dispatch appends the events of a type to: `<domain>_<env>.refined.<type>_events`."""
        domain, table = split_event_type(event_type)
        return f"{self.domain_catalog(domain)}.{REFINED_SCHEMA}.{table}{EVENTS_TABLE_SUFFIX}"

    def refined_table(self, domain: str, table: str) -> str:
        _check_identifier(table, "refined table")
        return f"{self.domain_catalog(domain)}.{REFINED_SCHEMA}.{table}"

    def exposed_view(self, domain: str, view: str) -> str:
        _check_identifier(view, "view")
        return f"{self.domain_catalog(domain)}.{EXPOSED_SCHEMA}.{view}"

    # ------------------------------------------------------------------ Volumes

    def volume_path(self, volume: str) -> str:
        if volume not in OPS_VOLUMES:
            raise ValueError(f"unknown Volume '{volume}', expected one of {', '.join(OPS_VOLUMES)}")
        return f"/Volumes/{self.technical_catalog}/{OPS_SCHEMA}/{volume}"

    def checkpoint_path(self, layer: str, flow_name: str, target: str) -> str:
        """Streaming checkpoint of a flow: one per layer, flow class and target (table or source)."""
        return f"{self.volume_path('checkpoints')}/{layer}/{flow_name}/{target}"

    def schema_location(self, flow_name: str, target: str) -> str:
        """Auto Loader schema location of a flow."""
        return f"{self.volume_path('schemas')}/{flow_name}/{target}"


def _check_identifier(value: str, what: str) -> None:
    if not _IDENTIFIER.match(value):
        raise ValueError(f"invalid {what} name '{value}': lower-case letters, digits and _ only")
