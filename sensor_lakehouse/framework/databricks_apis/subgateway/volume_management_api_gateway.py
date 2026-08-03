from pathlib import Path

from sensor_lakehouse.framework.databricks_apis.subgateway.generic_subgateway import GenericGateway


from pathlib import Path

from sensor_lakehouse.framework.databricks_apis.subgateway.generic_subgateway import GenericGateway


class FileUploaderAPIGateway(GenericGateway):
    def upload_file(self, src_path: Path, dest_path: Path) -> bool:
        with open(src_path, "rb") as file:
            data = file.read()

        self.call(
            path=f"fs/files{dest_path.as_posix()}?overwrite=true",
            method="PUT",
            raw_content=data
        )
        return True