"""Transformation: what a flow computes. DataFrames in, one DataFrame out, never a read or a write.

A subclass implements transform(**dataframes). A step may be a SQL file of the `sql/` folder next to the
subclass, run on temporary views named after the input DataFrames (one SELECT per file).
"""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from pyspark.sql import DataFrame


class Transformation:
    SQL_DIRECTORY: ClassVar[str] = "sql"

    def __init__(self, parameters: dict[str, str] | None = None) -> None:
        self.parameters = parameters or {}

    def transform(self, **dataframes: DataFrame) -> DataFrame:
        raise NotImplementedError

    def _execute_sql(self, file_name: str, **dataframes: DataFrame) -> DataFrame:
        """Runs `sql/<file_name>`; each DataFrame is a temporary view named after its keyword."""
        if not dataframes:
            raise ValueError(f"{file_name}: at least one input DataFrame is required")
        for view_name, dataframe in dataframes.items():
            dataframe.createOrReplaceTempView(view_name)
        spark = next(iter(dataframes.values())).sparkSession
        return spark.sql(self._read_sql(file_name))

    def _read_sql(self, file_name: str) -> str:
        path = Path(inspect.getfile(type(self))).parent / self.SQL_DIRECTORY / file_name
        if not path.is_file():
            raise FileNotFoundError(f"SQL file not found: {path}")
        return path.read_text(encoding="utf-8")
