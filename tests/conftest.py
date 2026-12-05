from __future__ import annotations

import pytest
from scratch import Client, Server, stub_plugins


@pytest.fixture(scope="session")
def stubs(tmp_path_factory):
    return stub_plugins(tmp_path_factory.mktemp("stubs"))


@pytest.fixture
def scratch(request, tmp_path, stubs):
    """A scratch server that is not started yet, so a test can give it a starter file."""
    server = Server(tmp_path)
    server.use(stubs)
    request.addfinalizer(server.kill)
    return server


@pytest.fixture
def server(scratch):
    scratch.start()
    return scratch


@pytest.fixture
def client(request, server):
    client = Client(server)
    request.addfinalizer(client.close)
    return client
