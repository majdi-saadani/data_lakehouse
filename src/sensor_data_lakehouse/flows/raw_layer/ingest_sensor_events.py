from sensor_data_lakehouse.framework.flow import Flow


class IngestSensorEvents(Flow):

    def __init__(self):
        super().__init__()

    def run(self):
        query = (self.spark.readStream.format("cloudFiles")
                 .option("cloudFiles.format", "json")
                 .option("cloudFiles.schemaLocation", self.get_schemas_checkpoint())
                 .load("/Volumes/workspace/default/raw_data")
                 .writeStream
                 .option("checkpointLocation", self.get_volumes_checkpoint())
                 .option("mergeSchema", "true")
                 .trigger(availableNow=True)
                 .toTable("workspace.raw.raw_data"))

        query.awaitTermination()
        return True
