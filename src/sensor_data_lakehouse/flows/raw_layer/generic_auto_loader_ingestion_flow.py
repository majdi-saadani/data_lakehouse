import inspect
import os
from pyspark.sql.types import StructType
from pyspark.sql.functions import input_file_name, expr
from sensor_data_lakehouse.framework.flow import Flow


class GenericAutoLoaderIngestionFlow(Flow):
    """
            Standard cloudfile data reader.
            Read the data using cloudfile (aka Databricks Autoloader)
                and add a _sourceFile column at the end to keep track of data structure
    """
    def __init__(self,
                 input_file_type: str,
                 landing_path: str,
                 destination_table_name: str,
                 partitioned_by: str = None,
                 parameters=None,
                 schema: StructType = None,
                 infer_column_types: bool = None,
                 schema_hint: str = None,
                 csv_header: bool = True,
                 csv_delimiter: str = ";",
                 csv_quote: str = None,
                 csv_escape: str = None,
                 include_existing_files: str = "false"):

        super().__init__(parameters=parameters)
        self.base_path = os.path.dirname(inspect.getfile(self.__class__))
        self.input_file_type = input_file_type
        self.landing_path = landing_path
        self.destination_table_name = destination_table_name
        self.csv_header = csv_header
        self.infer_column_types = infer_column_types
        self.schema_hint = schema_hint
        self.schema = schema
        self.delimiter = csv_delimiter
        self.csv_quote = csv_quote
        self.csv_escape = csv_escape
        self.partitioned_by = partitioned_by
        self.include_existing_files = include_existing_files

    def load_data(self):

        basic_reader = self.spark.readStream \
            .format("cloudFiles") \
            .option("cloudFiles.format", self.input_file_type) \
            .option("cloudFiles.includeExistingFiles", self.include_existing_files)\
            .option("cloudFiles.schemaLocation", self.get_schemas_checkpoint())
        if self.schema:
            reader_with_schema = basic_reader.schema(self.schema) \
                .option("cloudFiles.schemaHints", self.schema_hint) \
                .option("cloudFiles.inferColumnTypes", self.infer_column_types)
        else:
            print("using schema inference and evolution capabilities")
            reader_with_schema = basic_reader \
                .option("cloudFiles.schemaHints", self.schema_hint) \
                .option("cloudFiles.inferColumnTypes", self.infer_column_types)

        reader_with_schema = reader_with_schema \
            .option("delimiter", self.delimiter) \
            .option("header", self.csv_header)

        if self.csv_quote:
            reader_with_schema = reader_with_schema.option("quote", self.csv_quote)

        if self.csv_escape:
            reader_with_schema = reader_with_schema.option("escape", self.csv_escape)

        reader_with_schema = reader_with_schema\
            .load(self.landing_path) \
            .withColumn("_sourceFile", input_file_name()) \
            .withColumn("_uuid", expr("uuid()"))

        if self.partitioned_by is not None:
            reader_with_schema = reader_with_schema \
                .withColumn("_partition", expr(f"date_format({self.partitioned_by},'yyyy-MM')"))

        return reader_with_schema
