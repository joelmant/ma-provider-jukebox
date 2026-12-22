"""The plugin instance the server loads."""

import asyncio
import contextlib
import errno
import json
from pathlib import Path
from typing import Final, override

from aiohttp import hdrs, web
from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType
from music_assistant_models.errors import SetupFailedError

from music_assistant.models.plugin import PluginProvider

from .portal import Portal

CONF_PORTAL_PORT: Final = "portal_port"
DEFAULT_PORTAL_PORT: Final = 8100

HOST_PAGE_FOLDER: Final = Path(__file__).parent / "web" / "host"
# the files of the host page and their content types, by path below the page's root
HOST_PAGE_FILES: Final = {
    "": ("index.html", "text/html"),
    "host.css": ("host.css", "text/css"),
    "host.js": ("host.js", "text/javascript"),
    "text.js": ("text.js", "text/javascript"),
}
# the server adds a policy of its own, which sandboxes the page
HOST_PAGE_CSP: Final = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'"
)
# seconds between two updates of an open host page
HOST_UPDATE_INTERVAL: Final = 2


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

    @override
    async def handle_page_request(self, request: web.Request, path: str) -> web.StreamResponse:
        """
        Serve the host page. The server has checked that the user is an admin.

        :param request: The request.
        :param path: The path below the page's root.
        """
        if request.method != hdrs.METH_GET:
            return web.Response(status=405, headers={hdrs.ALLOW: hdrs.METH_GET})
        if path == "events":
            return await self._stream_status(request)
        if path not in HOST_PAGE_FILES:
            return web.Response(status=404)
        name, content_type = HOST_PAGE_FILES[path]
        text = await asyncio.to_thread((HOST_PAGE_FOLDER / name).read_text, encoding="utf-8")
        return web.Response(
            text=text,
            content_type=content_type,
            headers={hdrs.CONTENT_SECURITY_POLICY: HOST_PAGE_CSP},
        )

    async def _stream_status(self, request: web.Request) -> web.StreamResponse:
        """Send the status to an open host page until it closes or the server ends the page."""
        response = web.StreamResponse(headers={hdrs.CONTENT_TYPE: "text/event-stream"})
        await response.prepare(request)
        status = json.dumps({"portal_port": self._portal.port if self._portal else None})
        with contextlib.suppress(ConnectionResetError):
            while True:
                await response.write(f"data: {status}\n\n".encode())
                await asyncio.sleep(HOST_UPDATE_INTERVAL)
        return response
