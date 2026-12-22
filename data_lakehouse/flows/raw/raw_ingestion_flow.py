"""RawIngestionFlow: base of the raw flows. A source is read as it is and appended to lakehouse_<env>.raw.<target_table>.

This class gives the steps; each raw flow implements read_records() (its source) and run(), which calls:

    records = self.read_records()             # the source, as a streaming DataFrame
    records = self.add_raw_columns(records)   # the common raw columns below
    self.write_records(records)               # append to the target table

Every raw table has the same columns, whatever the source, so the refined dispatch reads any of them:

    value             the record as received (JSON text of an envelope)
    _source           kinesis | autoloader
    _ingested_at      when this flow wrote the row
    _partition_key, _sequence_number, _shard_id, _arrival_time     Kinesis only (null otherwise)
    _source_file      Auto Loader only (null otherwise)

No transformation here: parsing and checks happen in the refined layer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from data_lakehouse.framework.flow import Flow

if TYPE_CHECKING:
    from pyspark.sql import DataFrame

RAW_COLUMNS: tuple[tuple[str, str], ...] = (
    ("value", "string"),
    ("_source", "string"),
    ("_ingested_at", "timestamp"),
    ("_partition_key", "string"),
    ("_sequence_number", "string"),
    ("_shard_id", "string"),
    ("_arrival_time", "timestamp"),
    ("_source_file", "string"),
)


class RawIngestionFlow(Flow):
    LAYER = "raw"
    SOURCE: ClassVar[str] = ""          # value of the _source column

    def __init__(self, parameters: dict[str, str], **kwargs) -> None:
        super().__init__(parameters, **kwargs)
        self.target_table = self.naming.raw_table(self.parameters["target_table"])   # refuses a bad name

    def read_records(self) -> DataFrame:
        """The source as a streaming DataFrame: `value` plus the technical columns the source has.
        Implemented by each raw flow."""
        raise NotImplementedError

    def add_raw_columns(self, records: DataFrame) -> DataFrame:
        """Adds _source and _ingested_at, then keeps RAW_COLUMNS in their order (null when the source has none)."""
        from pyspark.sql import functions as F

        records = records.withColumn("_source", F.lit(self.SOURCE)).withColumn("_ingested_at", F.current_timestamp())
        return records.select(*[
            (F.col(name) if name in records.columns else F.lit(None)).cast(spark_type).alias(name)
            for name, spark_type in RAW_COLUMNS
        ])

    def write_records(self, records: DataFrame) -> int:
        """Appends the records to the target table (availableNow, then stops). Returns the rows read."""
        self.log.info("raw_ingestion_started", source=self.SOURCE, target_table=self.target_table)
        return self.append_stream(records, self.target_table, self.checkpoint_path(self.parameters["target_table"]))
