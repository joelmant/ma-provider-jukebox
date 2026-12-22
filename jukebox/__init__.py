"""
Jukebox plugin for Music Assistant.

Guests at a party pick songs from their phones, which play ahead of a default playlist.
"""

from typing import TYPE_CHECKING

from .provider import JukeboxProvider

if TYPE_CHECKING:
    from music_assistant_models.config_entries import ProviderConfig
    from music_assistant_models.provider import ProviderManifest

    from music_assistant.mass import MusicAssistant
    from music_assistant.models import ProviderInstanceType


async def setup(
    mass: MusicAssistant, manifest: ProviderManifest, config: ProviderConfig
) -> ProviderInstanceType:
    """
    Create the plugin instance the server asks for.

    :param mass: The server.
    :param manifest: The manifest of this plugin.
    :param config: The config of the instance.
    """
    return JukeboxProvider(mass, manifest, config)
