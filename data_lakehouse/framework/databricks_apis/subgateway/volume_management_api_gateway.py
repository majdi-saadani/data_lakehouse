"""Files API on Unity Catalog Volumes: upload, delete, list, purge."""

from pathlib import Path

from data_lakehouse.framework.databricks_apis.subgateway.generic_subgateway import GenericGateway


class VolumeManagementAPIGateway(GenericGateway):
    """Files of a Volume, addressed by their absolute Volume path (built by framework/naming.py)."""

    def upload_file_to_volume(self, src_path: Path, dest_path: Path) -> bool:
        with open(src_path, "rb") as file:
            data = file.read()

        self.call(
            path=f"fs/files{dest_path.as_posix()}?overwrite=true",
            method="PUT",
            raw_content=data
        )
        return True

    def delete_file_from_volume(self, dest_path: Path) -> bool:
        self.call(
            path=f"fs/files{dest_path.as_posix()}",
            method="DELETE"
        )
        return True

    def list_files_in_volume(self, dest_path: Path, page_size: int = 1000) -> list[Path]:
        """Files (not directories) directly under `dest_path`, every page."""
        all_entries = []
        page_token = None

        while True:
            params = {"page_size": page_size}
            if page_token:
                params["page_token"] = page_token

            response = self.call(
                path=f"fs/directories{dest_path.as_posix()}",
                method="GET",
                content=params
            )

            result = response.json()
            all_entries.extend(result.get("contents", []))

            page_token = result.get("next_page_token")
            if not page_token:
                break

        return [Path(entry["path"]) for entry in all_entries if not entry.get("is_directory")]

    def purge_volume(self, path: Path):
        """Deletes every file directly under `path` (sub-directories are kept)."""
        for file in self.list_files_in_volume(dest_path=path):
            self.delete_file_from_volume(dest_path=file)
