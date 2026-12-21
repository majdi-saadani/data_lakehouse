"""The only access to dbutils (widgets and secrets). dbutils exists on Databricks only.

Everything else in the package receives plain values, so it can be tested without Databricks:
tests pass a fake with the same methods.
"""

from __future__ import annotations

from typing import Any


class DbutilsGateway:
    def __init__(self, dbutils: Any = None) -> None:
        self._dbutils = dbutils

    @property
    def dbutils(self) -> Any:
        if self._dbutils is None:
            self._dbutils = _load_dbutils()
        return self._dbutils

    def define_text_widget(self, name: str, default: str) -> None:
        """Creates the widget if it does not exist, so a notebook can also be run by hand."""
        self.dbutils.widgets.text(name, default)

    def widget(self, name: str) -> str | None:
        """Value of a widget (job and task parameters arrive as widgets), None if it is not defined."""
        try:
            return self.dbutils.widgets.get(name)
        except Exception:  # noqa: BLE001 - dbutils raises a Java error wrapper for an undefined widget
            return None

    def secret(self, scope: str, key: str) -> str:
        """A secret of a Databricks secret scope. Never log it."""
        return self.dbutils.secrets.get(scope=scope, key=key)


def _load_dbutils() -> Any:
    try:
        from databricks.sdk.runtime import dbutils  # Databricks runtime (notebooks, jobs, serverless)
    except ImportError as exc:
        raise RuntimeError("dbutils is only available on Databricks") from exc
    return dbutils
