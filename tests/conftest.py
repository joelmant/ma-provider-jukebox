"""
Enable the server's test fixture, and give the plugin a free port.

`mass` gives a started server in dev mode with this repository as its local provider folder.
"""

import socket

import pytest

from music_assistant.mass import MusicAssistant
from tests import DOMAIN

pytest_plugins = ["music_assistant.testing"]


@pytest.fixture
def portal_port(
    unused_tcp_port: int,
    mass: MusicAssistant,  # noqa: ARG001 - the plugin can be imported once the server runs
    monkeypatch: pytest.MonkeyPatch,
) -> int:
    """Have the plugin open the portal on a free port, as the usual one may be in use."""
    # the server imports the plugin as one of its own providers
    module = f"music_assistant.providers.{DOMAIN}.provider"
    monkeypatch.setattr(f"{module}.DEFAULT_PORTAL_PORT", unused_tcp_port)
    return unused_tcp_port


@pytest.fixture
async def instance_id(
    mass: MusicAssistant,
    portal_port: int,  # noqa: ARG001 - sets the port the plugin opens
) -> str:
    """Add the plugin to the server, as the host does in the settings."""
    step = await mass.config.setup_provider(DOMAIN)
    assert step.result is not None
    return str(step.result["instance_id"])


def port_is_free(port: int) -> bool:
    """Return whether nothing listens on a port, on any address."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        # as servers do: connections that ended a moment ago do not count, a listener does
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("0.0.0.0", port))  # noqa: S104 - what the portal binds to
        except OSError:
            return False
        return True
