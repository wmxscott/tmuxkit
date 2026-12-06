from __future__ import annotations

from pathlib import Path

import pytest
from scratch import Client, Plugins, Server, git, stub_plugins

from tmuxkit import persistence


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


@pytest.fixture(scope="session")
def released(tmp_path_factory) -> Path:
    """resurrect and continuum at their pinned tags, cloned from GitHub once a session."""
    sources = tmp_path_factory.mktemp("released")
    for repo, pinned in persistence.PLUGINS:
        destination = str(sources / repo.partition("/")[2])
        url = f"https://github.com/{repo}"
        result = git("clone", "-q", "--bare", "--depth", "1", "--branch", pinned, url, destination)
        if result.returncode:
            pytest.skip(f"can't clone {repo} from GitHub: {result.stderr.strip()}")
    return sources


@pytest.fixture
def alone(scratch, released, tmp_path):
    """A server, not started yet, that loads the real plugins into an empty folder, as the only
    tmux server: continuum adds its save to status-right only when it finds no other, and this
    machine's own tmux would count, so `ps` finds none."""
    scratch.use(Plugins(released, tmp_path / "plugins"))
    ps = scratch.bin / "ps"
    ps.write_text("#!/bin/sh\n", encoding="utf-8")
    ps.chmod(0o755)
    return scratch


@pytest.fixture
def persisting(alone):
    alone.start()
    return alone
