"""
The web server guests reach with their phones, on a port of its own.

It answers its own fixed paths only and knows nothing of the server the plugin runs in.
"""

import asyncio
import logging
from pathlib import Path
from typing import Final

from aiohttp import web

# every IPv4 address of the machine, and no IPv6: firewalls for guests often cover IPv4 only
LISTEN_ADDRESS: Final = "0.0.0.0"  # noqa: S104 - guests come from another network
# how long a request still being answered can hold up a stop, in seconds
STOP_TIMEOUT: Final = 2
TEST_PAGE: Final = Path(__file__).parent / "web" / "guest" / "test-page.txt"


class Portal:
    """The guest portal: open between `start` and `stop`."""

    def __init__(self, port: int, logger: logging.Logger) -> None:
        """
        Initialize a portal that is not open yet.

        :param port: The port to open.
        :param logger: The logger of the plugin.
        """
        self.port = port
        self._logger = logger
        self._runner: web.AppRunner | None = None

    async def start(self) -> None:
        """
        Open the port.

        Nothing stays open when this fails or is cancelled.

        :raises OSError: The port can not be opened, such as when another program uses it.
        """
        app = web.Application(logger=self._logger)
        app.router.add_get("/", self._show_test_page)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=STOP_TIMEOUT)
        try:
            await runner.setup()
            await web.TCPSite(runner, LISTEN_ADDRESS, self.port).start()
        except BaseException:
            await runner.cleanup()
            raise
        self._runner = runner
        self._logger.info("The guest portal is open on port %s", self.port)

    async def stop(self) -> None:
        """Close the port and every connection to it."""
        if (runner := self._runner) is None:
            return
        self._runner = None
        await runner.cleanup()
        self._logger.info("The guest portal on port %s is closed", self.port)

    async def _show_test_page(self, request: web.Request) -> web.Response:
        """Show callers the address their request came from, which guests will be told apart by."""
        text = await asyncio.to_thread(TEST_PAGE.read_text, encoding="utf-8")
        return web.Response(
            text=text.format(address=request.remote),
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )
