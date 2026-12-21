"""Notebook entry point: widgets -> parameters -> flow.run().

A notebook only installs the wheel and calls launch(<FlowClass>). Job and task parameters arrive as
widgets; a text widget is defined for every declared parameter, so the notebook also runs by hand.
"""

from __future__ import annotations

from data_lakehouse.framework.dbutils_gateway import DbutilsGateway
from data_lakehouse.framework.flow import Flow
from data_lakehouse.framework.logging import configure_logging, get_logger

log = get_logger(__name__)


def read_parameters(flow_class: type[Flow], dbutils: DbutilsGateway) -> dict[str, str]:
    """Non-empty widget values of the declared parameters (defaults and checks: Flow.bind_parameters)."""
    values: dict[str, str] = {}
    for parameter in flow_class.declared_parameters():
        dbutils.define_text_widget(parameter.name, parameter.default or "")
        value = dbutils.widget(parameter.name)
        if value:
            values[parameter.name] = value
    return values


def launch(flow_class: type[Flow], dbutils: DbutilsGateway | None = None, **overrides: str) -> None:
    """Builds the flow from the widgets (plus `overrides`, for a notebook that fixes a value) and runs it."""
    dbutils = dbutils or DbutilsGateway()
    parameters = flow_class.bind_parameters({**read_parameters(flow_class, dbutils), **overrides})
    configure_logging(log_level=parameters["log_level"], environment="databricks")
    log.info("flow_started", flow=flow_class.get_flow_name(), parameters=parameters)
    flow_class(parameters, dbutils=dbutils).run()
    log.info("flow_finished", flow=flow_class.get_flow_name())
