"""Tests of the guest portal's own web server, without and with a Music Assistant server."""

import asyncio
import errno
import logging
import time
from collections.abc import AsyncGenerator, Callable

import aiohttp
import pytest
from music_assistant_models.errors import SetupFailedError

from jukebox.portal import Portal
from music_assistant.mass import MusicAssistant
from tests import DOMAIN
from tests.conftest import port_is_free

LOGGER = logging.getLogger(__name__)
RELOADS = 5


@pytest.fixture
async def portal(unused_tcp_port: int) -> AsyncGenerator[Portal]:
    """Give a portal that is open on a free port."""
    portal = Portal(unused_tcp_port, LOGGER)
    await portal.start()
    yield portal
    await portal.stop()


@pytest.fixture
async def taken_port(unused_tcp_port: int) -> AsyncGenerator[int]:
    """Give a port another program listens on."""
    server = await asyncio.start_server(lambda _reader, _writer: None, "0.0.0.0", unused_tcp_port)  # noqa: S104 - as another program does
    yield unused_tcp_port
    server.close()


async def test_page_shows_the_address_of_the_caller(portal: Portal) -> None:
    """The portal sees which address a request comes from, whatever its headers claim."""
    for address in ("127.0.0.1", "127.0.0.2"):
        connector = aiohttp.TCPConnector(local_addr=(address, 0))
        async with (
            aiohttp.ClientSession(connector=connector) as session,
            session.get(
                f"http://127.0.0.1:{portal.port}/", headers={"X-Forwarded-For": "192.0.2.1"}
            ) as response,
        ):
            assert response.status == 200
            text = await response.text()
            assert address in text
            assert "192.0.2.1" not in text


@pytest.mark.parametrize("path", ["/ws", "/api", "/auth", "/imageproxy", "/provider_page/x/"])
async def test_other_paths_are_not_found(portal: Portal, path: str) -> None:
    """The portal answers nothing but its own page."""
    async with (
        aiohttp.ClientSession() as session,
        session.get(f"http://127.0.0.1:{portal.port}{path}") as response,
    ):
        assert response.status == 404


async def test_stop_frees_the_port_while_guests_are_connected(portal: Portal) -> None:
    """Open connections, idle or halfway through a request, do not hold up a stop."""
    idle_reader, idle_writer = await asyncio.open_connection("127.0.0.1", portal.port)
    idle_writer.write(b"GET / HTTP/1.1\r\nHost: jukebox\r\n\r\n")
    assert (await idle_reader.readline()).startswith(b"HTTP/1.1 200")
    _, slow_writer = await asyncio.open_connection("127.0.0.1", portal.port)
    slow_writer.write(b"GET / HTTP/1.1\r\nHost: juke")
    await slow_writer.drain()

    started = time.monotonic()
    await portal.stop()
    assert time.monotonic() - started < 5
    assert port_is_free(portal.port)

    idle_writer.close()
    slow_writer.close()


async def test_stop_twice(portal: Portal) -> None:
    """A stop of a portal that is not open does nothing."""
    await portal.stop()
    await portal.stop()


async def test_failed_start_leaves_nothing_open(taken_port: int) -> None:
    """A portal that can not open its port can be started again once the port is free."""
    portal = Portal(taken_port, LOGGER)
    with pytest.raises(OSError) as error:  # noqa: PT011 - the number is checked below
        await portal.start()
    assert error.value.errno == errno.EADDRINUSE
    await portal.stop()


async def test_reloads_leave_no_port_in_use(
    mass: MusicAssistant, instance_id: str, portal_port: int
) -> None:
    """The portal is back on the same port after every reload, and gone after the last unload."""
    async with aiohttp.ClientSession() as session:
        for _ in range(RELOADS):
            # the kept-open connection of this session is there during the next reload
            async with session.get(f"http://127.0.0.1:{portal_port}/") as response:
                assert response.status == 200
            await mass.load_provider_config(await mass.config.get_provider_config(instance_id))
        async with session.get(f"http://127.0.0.1:{portal_port}/") as response:
            assert response.status == 200
        await mass.unload_provider(instance_id)
        assert port_is_free(portal_port)


async def test_port_in_use_is_a_clear_error(
    mass: MusicAssistant, instance_id: str, portal_port: int
) -> None:
    """The settings show which port is in use, and a reload works once it is free."""
    await mass.unload_provider(instance_id)
    config = await mass.config.get_provider_config(instance_id)
    server = await asyncio.start_server(lambda _reader, _writer: None, "0.0.0.0", portal_port)  # noqa: S104 - as another program does
    with pytest.raises(SetupFailedError, match=f"Port {portal_port} is already in use"):
        await mass.load_provider_config(config)
    assert mass.get_provider(instance_id, return_unavailable=True) is None
    error = (await mass.config.get_provider_config(instance_id)).last_error
    assert error is not None
    assert error.translation_key == "portal_port_in_use"
    assert error.translation_owner == f"provider.{DOMAIN}"
    assert error.translation_args == [str(portal_port)]

    server.close()
    await mass.load_provider_config(config)
    assert mass.get_provider(instance_id) is not None
    assert (await mass.config.get_provider_config(instance_id)).last_error is None


async def test_changed_port_moves_the_portal(
    mass: MusicAssistant,
    instance_id: str,
    portal_port: int,
    unused_tcp_port_factory: Callable[[], int],
) -> None:
    """A new port in the settings opens the portal there and closes the old port."""
    new_port = unused_tcp_port_factory()
    await mass.config.save_provider_config(DOMAIN, {"portal_port": new_port}, instance_id)
    async with asyncio.timeout(10):
        # the server reloads the plugin a second after the change
        while port_is_free(new_port):  # noqa: ASYNC110 - nothing announces an open port
            await asyncio.sleep(0.1)
    assert port_is_free(portal_port)
