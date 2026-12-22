"""Tests of the host page, requested from a real server at the address it hands out."""

import asyncio
import json
from collections.abc import AsyncGenerator

import aiohttp
import pytest
from music_assistant_models.auth import Scope, User, UserRole
from music_assistant_models.errors import InsufficientPermissions

from music_assistant.controllers.webserver.helpers.auth_middleware import user_auth_context
from music_assistant.mass import MusicAssistant
from tests import DOMAIN


@pytest.fixture
async def admin(mass: MusicAssistant) -> User:
    """Give an admin of the server."""
    return await mass.webserver.auth.create_user("host", role=UserRole.ADMIN)


@pytest.fixture
async def page(
    mass: MusicAssistant, instance_id: str, admin: User
) -> AsyncGenerator[aiohttp.ClientSession]:
    """Give a session at the address of the host page, opened by an admin."""
    provider = mass.get_provider(instance_id)
    assert provider is not None
    await provider.initialized.wait()
    with user_auth_context(admin):
        address = mass.open_provider_page(instance_id)
    async with aiohttp.ClientSession(f"{mass.webserver.base_url}/{address}") as session:
        yield session


async def test_page_is_for_admins_only(mass: MusicAssistant, instance_id: str) -> None:
    """The app lists the page by its scope, and the server refuses everyone without it."""
    page = mass.get_provider_manifest(DOMAIN).page
    assert page is not None
    assert page.scope == Scope.CONFIG_PROVIDERS_WRITE
    provider = mass.get_provider(instance_id)
    assert provider is not None
    await provider.initialized.wait()
    for role in (UserRole.USER, UserRole.GUEST):
        user = await mass.webserver.auth.create_user(f"a-{role}", role=role)
        with user_auth_context(user), pytest.raises(InsufficientPermissions):
            mass.open_provider_page(instance_id)


async def test_page_and_its_files(page: aiohttp.ClientSession) -> None:
    """The page and the files it loads are served sandboxed, and nothing else is."""
    for path, content_type in (
        ("", "text/html"),
        ("host.css", "text/css"),
        ("host.js", "text/javascript"),
        ("text.js", "text/javascript"),
    ):
        async with page.get(path) as response:
            assert response.status == 200, path
            assert response.content_type == content_type
            policies = response.headers.getall("Content-Security-Policy")
            assert any("default-src 'none'" in policy for policy in policies)
            assert any(policy.startswith("sandbox") for policy in policies)
            assert not any("allow-same-origin" in policy for policy in policies)
    for path in ("index.html", "..%2fmanifest.json", "nothing"):
        async with page.get(path) as response:
            assert response.status == 404, path
    async with page.post("") as response:
        assert response.status == 405


async def test_page_updates_live(page: aiohttp.ClientSession, portal_port: int) -> None:
    """An open page gets one update after the other."""
    async with asyncio.timeout(20), page.get("events") as response:
        assert response.content_type == "text/event-stream"
        for _ in range(3):
            line = await response.content.readline()
            assert json.loads(line.removeprefix(b"data: ")) == {"portal_port": portal_port}
            assert await response.content.readline() == b"\n"


async def test_reload_ends_the_page(
    mass: MusicAssistant, instance_id: str, page: aiohttp.ClientSession
) -> None:
    """A reload is not held up by an open page, whose address is gone afterwards."""
    async with asyncio.timeout(20), page.get("events") as response:
        await response.content.readline()
        await mass.load_provider_config(await mass.config.get_provider_config(instance_id))
        with pytest.raises(aiohttp.ClientPayloadError):
            await response.content.read()
    async with page.get("") as response:
        assert response.status == 410
