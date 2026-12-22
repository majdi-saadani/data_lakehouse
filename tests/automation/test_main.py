"""python -m automation <module>: the first argument picks the module, the rest goes to it."""

import pytest

from automation import __main__ as automation


def test_module_receives_the_remaining_arguments(monkeypatch):
    calls = []
    monkeypatch.setitem(automation.MODULES, "scope_upload", calls.append)

    automation.main(["scope_upload", "--check-only"])

    assert calls == [["--check-only"]]


def test_every_module_is_listed():
    assert set(automation.MODULES) == {"bundle_deploy", "wheel_upload", "scope_upload"}


@pytest.mark.parametrize("argv", [[], ["unknown_module"]])
def test_missing_or_unknown_module_is_refused(argv):
    with pytest.raises(SystemExit):
        automation.main(argv)
