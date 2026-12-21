"""Flow: base class of every flow. One flow = one class = one file, run from a notebook by flow_launcher.launch.

A flow declares its parameters (job and task parameters, always strings), reads, calls one transformation
and writes. The SparkSession is created on first use only, so a flow can be built in tests without Spark.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from data_lakehouse.framework.dbutils_gateway import DbutilsGateway
from data_lakehouse.framework.logging import get_logger
from data_lakehouse.framework.naming import Naming

if TYPE_CHECKING:
    from pyspark.sql import DataFrame, SparkSession


@dataclass(frozen=True)
class Parameter:
    """A flow parameter. No default means required."""

    name: str
    default: str | None = None
    description: str = ""

    @property
    def required(self) -> bool:
        return self.default is None


COMMON_PARAMETERS = (
    Parameter("env", description="Environment: dev, prod... (catalogs <domain>_<env> and lakehouse_<env>)"),
    Parameter("log_level", default="INFO", description="DEBUG, INFO, WARNING or ERROR"),
)


class Flow:
    LAYER: ClassVar[str] = ""                            # raw | refined | exposed (part of checkpoint paths)
    PARAMETERS: ClassVar[tuple[Parameter, ...]] = ()     # parameters of this flow, on top of COMMON_PARAMETERS

    def __init__(self, parameters: dict[str, str], dbutils: DbutilsGateway | None = None,
                 spark: SparkSession | None = None) -> None:
        self.parameters = self.bind_parameters(parameters)
        self.naming = Naming(self.parameters["env"])
        self.dbutils = dbutils or DbutilsGateway()
        self.log = get_logger(type(self).__module__).bind(flow=self.get_flow_name())
        self._spark = spark

    # ------------------------------------------------------------------ parameters

    @classmethod
    def declared_parameters(cls) -> tuple[Parameter, ...]:
        return COMMON_PARAMETERS + cls.PARAMETERS

    @classmethod
    def bind_parameters(cls, given: dict[str, str]) -> dict[str, str]:
        """The values of a run: the given ones plus the defaults. ValueError if a name is unknown or missing."""
        declared = {parameter.name: parameter for parameter in cls.declared_parameters()}
        unknown = sorted(given.keys() - declared.keys())
        if unknown:
            raise ValueError(f"{cls.get_flow_name()}: unknown parameter(s) {', '.join(unknown)} "
                             f"(declared: {', '.join(declared)})")
        missing = [name for name, parameter in declared.items() if parameter.required and not given.get(name)]
        if missing:
            raise ValueError(f"{cls.get_flow_name()}: missing required parameter(s) {', '.join(missing)}")
        return {name: given.get(name) or parameter.default for name, parameter in declared.items()}

    # ------------------------------------------------------------------ naming

    @classmethod
    def get_flow_name(cls) -> str:
        """The class name. It is part of the checkpoint paths: renaming a flow class restarts it from scratch."""
        return cls.__name__

    def checkpoint_path(self, target: str) -> str:
        return self.naming.checkpoint_path(self.LAYER, self.get_flow_name(), target)

    # ------------------------------------------------------------------ execution

    @property
    def spark(self) -> SparkSession:
        if self._spark is None:
            from pyspark.sql import SparkSession

            self._spark = SparkSession.builder.getOrCreate()
        return self._spark

    def run(self) -> None:
        raise NotImplementedError

    # ------------------------------------------------------------------ write helpers

    def append_stream(self, dataframe: DataFrame, table: str, checkpoint: str) -> int:
        """Appends what is new in a streaming DataFrame to `table`, then stops (availableNow: the only
        trigger serverless supports). The table is created on the first run. Returns the rows read."""
        query = (dataframe.writeStream
                 .option("checkpointLocation", checkpoint)
                 .trigger(availableNow=True)
                 .toTable(table))
        query.awaitTermination()
        rows = sum(_input_rows(progress) for progress in query.recentProgress)
        self.log.info("stream_appended", table=table, rows=rows)
        return rows


def _input_rows(progress: object) -> int:
    """numInputRows of a streaming progress (a dict in classic PySpark, an object with Spark Connect)."""
    value = progress.get("numInputRows") if isinstance(progress, dict) else getattr(progress, "numInputRows", 0)
    return int(value or 0)
