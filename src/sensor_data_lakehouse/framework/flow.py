import os.path

from pyspark.sql import SparkSession


class Flow(object):


    def __init__(self, parameters=None):
        if parameters is None:
            parameters = {}
        print(f"running {self.get_flow_name()}")
        self.default_volume_checkpoint_base = f"/Volumes/workspace/default/checkpoints"
        self.default_schemas_checkpoint_base = f"/Volumes/workspace/default/schemas"
        self.spark = SparkSession.builder.getOrCreate()

    def get_volumes_checkpoint(self):
        checkpoint_name = f"{self.default_volume_checkpoint_base}/{self.get_flow_name()}"
        return checkpoint_name

    def get_schemas_checkpoint(self):
        checkpoint_name = f"{self.default_schemas_checkpoint_base}/{self.get_flow_name()}"
        return checkpoint_name

    def get_flow_name(self) -> str:
        """
        Returns a normalized flow name

        Returns:

        """
        return self.__class__.__name__

    def run(self):
        raise NotImplementedError

