from pathlib import Path

from sensor_data_lakehouse.framework.databricks_apis.gataway import GenericGateway


class FileUploaderAPIGateway(GenericGateway):
    def __init__(self, gateway, version: str):
        super().__init__(gateway, version)

    def upload_file(self, src_path: Path, dest_path: Path) -> bool:
        print(f"{ self.__class__.__name__}")

        with open(src_path, "rb") as file:
            self.call(path=f"/api/2.0/fs/files{dest_path}", method="PUT", multipart_content={
                              "contents" : file,
                              "path" : (None , src_path),
                              "overwrite" : (None, True)
                          })
        return True
