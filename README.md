# Jukebox for Music Assistant

A community plugin for [Music Assistant](https://music-assistant.io) that lets party guests pick
songs from their phones. Their songs play in the order they were picked, ahead of a default
playlist that fills the gaps.

**Early development:** the plugin opens the port for guests and a page for the host, but both only
show test information.

Guests reach the plugin on port 8100 of the Music Assistant server, which can be changed in its
settings. No other port has to be open to them.

The host page is in the Music Assistant menu under **Extras > Jukebox**, for admins only. It ends when
the plugin reloads, such as after a change of its settings; open it again from the menu.

## Develop

You need [Docker](https://www.docker.com/products/docker-desktop/) and
[VS Code](https://code.visualstudio.com/) with the Dev Containers extension. Open the repository in
VS Code and choose **Reopen in Container**. The checks do not run on Windows outside the container,
because a requirement of the server has no Windows build.

- **Run it:** `scripts/run.sh` starts a server with the plugin on <http://localhost:8095>. Add the
  plugin under Settings > Plugins, then open <http://localhost:8100>. The server keeps its data in
  `.data/`.
- **Check it:**

  ```sh
  uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run codespell
  ```

The first `mypy` run takes several minutes; later runs use its cache.

The plugin is developed against the server release in the `music-assistant` line of
`pyproject.toml`. `scripts/server_pin.py` moves it to another release.

Community providers follow the
[community catalog rules](https://github.com/music-assistant/.github/blob/main/COMMUNITY_CATALOG_RULES.md).

## Licence

Apache-2.0, like Music Assistant.
