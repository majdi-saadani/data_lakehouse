"""IngestionAutoloaderFlow: generic Auto Loader, files of a folder -> lakehouse_<env>.raw.<target_table>, append only.

Every new file of `source_path` is read once (the checkpoint remembers the files already read).
- file_format=text (default): one row per line, `value` = the line (JSON lines of envelopes: plan B of the
  Kinesis ingestion, or a replay of data/events_sample.jsonl uploaded to the landing Volume);
- file_format=json or csv: Auto Loader parses the files (all columns as strings), `value` = the row as JSON text.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_lakehouse.flows.raw.raw_ingestion_flow import RawIngestionFlow
from data_lakehouse.framework.flow import Parameter

if TYPE_CHECKING:
    from pyspark.sql import DataFrame

FILE_FORMATS = ("text", "json", "csv")


class IngestionAutoloaderFlow(RawIngestionFlow):
    SOURCE = "autoloader"
    PARAMETERS = (
        Parameter("source_path", description="Folder to read, e.g. events/ of the landing Volume (bundle variable)"),
        Parameter("file_format", default="text", description="text (one row per line), json or csv (with header)"),
        Parameter("target_table", default="autoloader_events", description="Raw table, in lakehouse_<env>.raw"),
    )

    def __init__(self, parameters: dict[str, str], **kwargs) -> None:
        super().__init__(parameters, **kwargs)
        if self.parameters["file_format"] not in FILE_FORMATS:
            raise ValueError(f"file_format must be one of {', '.join(FILE_FORMATS)}")

    def run(self) -> None:
        records = self.read_records()
        records = self.add_raw_columns(records)
        self.write_records(records)

    def read_records(self) -> DataFrame:
        from pyspark.sql import functions as F

        file_format = self.parameters["file_format"]
        reader = self.spark.readStream.format("cloudFiles").option("cloudFiles.format", file_format)
        if file_format != "text":
            reader = (reader
                      .option("cloudFiles.schemaLocation",
                              self.naming.schema_location(self.get_flow_name(), self.parameters["target_table"]))
                      .option("cloudFiles.inferColumnTypes", "false"))
        if file_format == "csv":
            reader = reader.option("header", "true")
        files = reader.load(self.parameters["source_path"])

        value = F.col("value") if file_format == "text" else F.to_json(F.struct(*[F.col(c) for c in files.columns]))
        return files.select(value.alias("value"), F.col("_metadata.file_path").alias("_source_file"))
