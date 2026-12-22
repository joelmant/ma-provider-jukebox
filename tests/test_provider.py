"""Tests of the plugin, loaded by a real server."""

import pytest
from music_assistant_models.enums import ProviderTier, ProviderType

from music_assistant.mass import MusicAssistant
from music_assistant.models.plugin import PluginProvider
from tests import DOMAIN


@pytest.fixture
async def instance_id(mass: MusicAssistant) -> str:
    """Add the plugin to the server, as the host does in the settings."""
    step = await mass.config.setup_provider(DOMAIN)
    assert step.result is not None
    return str(step.result["instance_id"])


async def test_server_offers_a_community_plugin(mass: MusicAssistant) -> None:
    """The server takes the plugin from this repository as a community plugin."""
    manifest = mass.get_provider_manifest(DOMAIN)
    assert manifest.tier == ProviderTier.COMMUNITY
    assert manifest.type == ProviderType.PLUGIN


async def test_plugin_loads(mass: MusicAssistant, instance_id: str) -> None:
    """An added plugin finishes loading without an error."""
    await _assert_loaded(mass, instance_id)


async def test_plugin_reloads(mass: MusicAssistant, instance_id: str) -> None:
    """A reload, as after every change of a setting, replaces the instance."""
    before = mass.get_provider(instance_id)
    await mass.load_provider_config(await mass.config.get_provider_config(instance_id))
    assert mass.get_provider(instance_id) is not before
    await _assert_loaded(mass, instance_id)
    assert len([provider for provider in mass.providers if provider.domain == DOMAIN]) == 1


async def test_plugin_is_removed(mass: MusicAssistant, instance_id: str) -> None:
    """A removed plugin leaves no instance and no config."""
    await mass.config.remove_provider_config(instance_id)
    assert mass.get_provider(instance_id, return_unavailable=True) is None
    assert not await mass.config.get_provider_configs(provider_domain=DOMAIN)


async def _assert_loaded(mass: MusicAssistant, instance_id: str) -> None:
    """Check that the plugin is live and that the server recorded no error for it."""
    provider = mass.get_provider(instance_id)
    assert isinstance(provider, PluginProvider)
    await provider.initialized.wait()
    assert provider.available
    config = await mass.config.get_provider_config(instance_id)
    assert config.last_error is None
