"""Fixtures for offline tests. Nothing in this folder may use the network."""
import socket

import pytest
import responses


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test that tries to open a network connection."""

    def blocked(*args, **kwargs):
        raise RuntimeError("Offline tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


@pytest.fixture
def mocked_api():
    """Intercept `requests` calls. Unregistered URLs raise a ConnectionError."""
    with responses.RequestsMock() as api:
        yield api
