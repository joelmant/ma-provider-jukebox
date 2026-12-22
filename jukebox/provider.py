"""The plugin instance the server loads."""

from music_assistant.models.plugin import PluginProvider


class JukeboxProvider(PluginProvider):
    """Lets party guests pick songs on one player."""
