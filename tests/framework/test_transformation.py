"""Transformation base class: SQL steps read next to the subclass, run on temporary views (fake DataFrames)."""

import pytest

from data_lakehouse.framework.transformation import Transformation


class KeepPositiveTransformation(Transformation):
    def transform(self, measurements):
        return self._execute_sql("keep_positive.sql", measurements=measurements)


class FakeSparkSession:
    def __init__(self) -> None:
        self.queries: list[str] = []

    def sql(self, query: str) -> str:
        self.queries.append(query)
        return "result-dataframe"


class FakeDataFrame:
    def __init__(self, spark: FakeSparkSession) -> None:
        self.sparkSession = spark
        self.views: list[str] = []

    def createOrReplaceTempView(self, name: str) -> None:
        self.views.append(name)


def test_sql_step_runs_on_a_view_named_after_the_input():
    spark = FakeSparkSession()
    measurements = FakeDataFrame(spark)

    result = KeepPositiveTransformation().transform(measurements=measurements)

    assert result == "result-dataframe"
    assert measurements.views == ["measurements"]
    assert "SELECT * FROM measurements WHERE power_kw >= 0" in spark.queries[0]


def test_missing_sql_file_or_input_is_an_error():
    transformation = KeepPositiveTransformation()

    with pytest.raises(FileNotFoundError, match="nope.sql"):
        transformation._execute_sql("nope.sql", measurements=FakeDataFrame(FakeSparkSession()))
    with pytest.raises(ValueError, match="at least one input"):
        transformation._execute_sql("keep_positive.sql")


def test_transform_must_be_implemented():
    with pytest.raises(NotImplementedError):
        Transformation().transform()
