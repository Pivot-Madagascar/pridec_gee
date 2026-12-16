import importlib
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def load_fetcher(monkeypatch):
    """Import a fetcher's module with `ee` mocked, and return the module.

    import_module is needed because `pridec_gee.fetch_*` is the function, not the module.
    """

    def _load(name):
        module = importlib.import_module(f"pridec_gee.gee.{name}")
        monkeypatch.setattr(module, "ee", MagicMock())
        return module

    return _load
