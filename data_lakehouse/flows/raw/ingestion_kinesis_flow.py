"""IngestionKinesisFlow: the Kinesis stream of data-control-plane -> lakehouse_<env>.raw.<target_table>, append only.

Authentication: the access key of the read-only IAM user energy-lakehouse-reader-<env> (data-control-plane
Terraform), stored in the Databricks secret scope `aws_secret_scope` under aws_access_key_id and
aws_secret_access_key. The key never travels as a parameter value.

The checkpoint holds positions in the stream: when the stream is recreated, delete the checkpoint folder of
this flow (raw/IngestionKinesisFlow in the checkpoints Volume, see README.md) before the next run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_lakehouse.flows.raw.raw_ingestion_flow import RawIngestionFlow
from data_lakehouse.framework.flow import Parameter

if TYPE_CHECKING:
    from pyspark.sql import DataFrame

INITIAL_POSITIONS = ("trim_horizon", "earliest", "latest")


class IngestionKinesisFlow(RawIngestionFlow):
    SOURCE = "kinesis"
    PARAMETERS = (
        Parameter("stream_name", description="Kinesis stream, e.g. energy-sensor-events-dev"),
        Parameter("region", default="eu-west-1", description="AWS region of the stream"),
        Parameter("aws_secret_scope", default="aws-kinesis",
                  description="Secret scope holding aws_access_key_id and aws_secret_access_key"),
        Parameter("target_table", default="kinesis_events", description="Raw table, in lakehouse_<env>.raw"),
        Parameter("initial_position", default="trim_horizon",
                  description="Where a new checkpoint starts: trim_horizon (oldest record kept), earliest, latest"),
    )

    def __init__(self, parameters: dict[str, str], **kwargs) -> None:
        super().__init__(parameters, **kwargs)
        if self.parameters["initial_position"] not in INITIAL_POSITIONS:
            raise ValueError(f"initial_position must be one of {', '.join(INITIAL_POSITIONS)}")

    def run(self) -> None:
        records = self.read_records()
        records = self.add_raw_columns(records)
        self.write_records(records)

    def read_records(self) -> DataFrame:
        from pyspark.sql import functions as F

        scope = self.parameters["aws_secret_scope"]
        stream = (self.spark.readStream.format("kinesis")
                  .option("streamName", self.parameters["stream_name"])
                  .option("region", self.parameters["region"])
                  .option("initialPosition", self.parameters["initial_position"])
                  .option("awsAccessKey", self.dbutils.secret(scope, "aws_access_key_id"))
                  .option("awsSecretKey", self.dbutils.secret(scope, "aws_secret_access_key"))
                  .load())
        return stream.select(
            F.col("data").cast("string").alias("value"),
            F.col("partitionKey").alias("_partition_key"),
            F.col("sequenceNumber").alias("_sequence_number"),
            F.col("shardId").alias("_shard_id"),
            F.col("approximateArrivalTimestamp").alias("_arrival_time"),
        )
