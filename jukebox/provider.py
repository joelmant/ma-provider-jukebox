"""The plugin instance the server loads."""

import errno
from typing import Final, override

from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType
from music_assistant_models.errors import SetupFailedError

from music_assistant.models.plugin import PluginProvider

from .portal import Portal

CONF_PORTAL_PORT: Final = "portal_port"
DEFAULT_PORTAL_PORT: Final = 8100


class JukeboxProvider(PluginProvider):
    """Lets party guests pick songs on one player."""

    _portal: Portal | None = None

    @override
    async def get_config_entries(self) -> tuple[ConfigEntry, ...]:
        """Return the settings of the plugin."""
        return (
            ConfigEntry(
                key=CONF_PORTAL_PORT,
                type=ConfigEntryType.INTEGER,
                default_value=DEFAULT_PORTAL_PORT,
                # the ports below need special rights
                range=(1024, 65535),
                advanced=True,
                requires_reload=True,
            ),
        )

    @override
    async def handle_async_init(self) -> None:
        """
        Open the guest portal.

        This has to stay the last step that can fail: the server does not call `unload` for a
        plugin that fails here, so an open port would stay in use until the server restarts.
        """
        port = self.get_config_value(CONF_PORTAL_PORT, return_type=int)
        portal = Portal(port, self.logger)
        try:
            await portal.start()
        except OSError as err:
            if err.errno == errno.EADDRINUSE:
                msg = (
                    f"Port {port} is already in use by another program. Stop that program, or "
                    "choose another portal port in the settings of the jukebox."
                )
                key = "portal_port_in_use"
            else:
                msg = f"Port {port} can not be opened for the guest portal."
                key = "portal_port_not_opened"
            raise SetupFailedError(
                msg,
                translation_key=key,
                translation_owner=self.translation_owner,
                translation_args=[str(port)],
            ) from err
        self._portal = portal

    @override
    async def unload(self, is_removed: bool = False) -> None:
        """
        Close the guest portal, before a reload opens it again.

        :param is_removed: Whether the plugin is removed from the server.
        """
        if self._portal is not None:
            await self._portal.stop()
            self._portal = None
