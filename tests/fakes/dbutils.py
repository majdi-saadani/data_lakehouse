"""Fake of the raw dbutils object, passed to DbutilsGateway(dbutils=...)."""


class FakeWidgets:
    def __init__(self, values: dict[str, str]) -> None:
        self.values = dict(values)          # job / task parameters already set
        self.defined: dict[str, str] = {}   # widgets created by the code: name -> default

    def text(self, name: str, default: str) -> None:
        # Like Databricks: defining a widget keeps the value a job parameter already gave it
        self.defined[name] = default
        self.values.setdefault(name, default)

    def get(self, name: str) -> str:
        if name not in self.values:
            raise RuntimeError(f"InputWidgetNotDefined: {name}")
        return self.values[name]


class FakeSecrets:
    def __init__(self, secrets: dict[tuple[str, str], str]) -> None:
        self.secrets = secrets

    def get(self, scope: str, key: str) -> str:
        return self.secrets[(scope, key)]


class FakeDbutils:
    def __init__(self, widgets: dict[str, str] | None = None,
                 secrets: dict[tuple[str, str], str] | None = None) -> None:
        self.widgets = FakeWidgets(widgets or {})
        self.secrets = FakeSecrets(secrets or {})
