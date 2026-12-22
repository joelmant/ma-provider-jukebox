# AGENTS.md

This repository is a community provider for Music Assistant, an async Python server that plays
music from streaming services and libraries on the user's own speakers. Servers install it from the
community catalog; the README links the rules of the catalog and says how to develop, test and
release.

## Never write code that

- gets around an account, a subscription tier, a region or a service's limit of streams, or gets
  around copy protection to give more than the service's own app gives the user's account
  (decoding protected audio with the user's own account to play it is fine);
- downloads, exports or archives music, or writes audio of a service to disk;
- hands a service's own audio address to anything outside the server (a media item, an API result
  or a route);
- calls a service's API without a throttler, asks again for what the cache holds, keeps sending
  while the service asks to wait, or walks its catalogue for one user action;
- sends the user's data anywhere but the service it connects to, loads code from somewhere else
  while it runs, or does something the manifest's description does not mention;
- offers AI assistants tools (`mcp_tools`) whose description or results do more than describe the
  tool and report what it did;
- mainly exists to load other providers, or third-party lists of sources;
- writes into the provider's own folder.

The [community catalog rules](https://github.com/music-assistant/.github/blob/main/COMMUNITY_CATALOG_RULES.md)
have the full text.

## How to work here

- `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run mypy` and
  `uv run codespell` must pass.
- Never block the event loop; wrap blocking calls in `asyncio.to_thread`.
- Requirements in `manifest.json` are package names with version specifiers only, and come as
  wheels for the Python version and platform of the server: a package that only comes as source
  cannot be installed.
- `provides` in `manifest.json` is for discovery only, such as the filters of the Marketplace;
  what the provider does always comes from its code. A music provider lists the media types it
  offers whatever its config or account (`artist`, `album`, `track`, `playlist`, `radio`,
  `podcast`, `audiobook`, `sound_effect`); a plugin lists its main features (`audio_source`, `ai`,
  `tts`, `scrobble`, `assistant`, `visualizer`, `recommendations`, `fun`).
- Follow the server's code style: Sphinx docstrings with `:param:`, the summary of a multi-line
  docstring on the line after the quotes, comments only where the code is not obvious.
- The server pin is the `music-assistant` line in `pyproject.toml`; change it only when asked,
  with `scripts/server_pin.py`.

# Jukebox project rules

Read context/jukebox-design-decisions.md before changing code. Work is tracked in
context/jukebox-backlog.md (JBX items). Decisions are JD-xx; requirements are R-xx.

The context/ folder is private and ignored by git. This repo is public.

## Never
- Commit anything from context/, use git add -f on it, or copy its text or screenshots into a
  tracked file. Code, tests and the README must make sense without it.
- Run git clean with -x or -X: it would delete context/.
- Write to, create, or delete any playlist. The default playlist is read-only (JD-08, R16).
- Trust the browser. Every limit and rule is checked on the server (JD-07).
- Put guest text or song titles into a page as HTML. Text only (JD-10).
- Expose MA's API, a token, an IP address, or a player or provider ID through the portal.
- Load scripts, styles or fonts from another host.
- Take a URL from a guest and fetch it.
- Import Music Assistant in portal.py, or pass it the MA server object. The portal reaches
  the rest only through guest_service.py (JD-13). Adding a guest route needs my approval.
- Create an MA user, join code or token for a guest.
- Search Spotify while a guest is typing, or repeat a request the cache can answer (JD-15).
- Import Music Assistant in jukebox/core/. Touch MA's queue only in playback.py, and
  search or resolve songs only in catalogue.py.
- Write files into the plugin's own folder. Use the MA storage path.
- Import code from MA's party provider. Read it for reference only.
- Change the server pin, add a dependency, or change a JD decision without asking me.

## Always
- Check MA behaviour in the installed server source for the pinned version. Do not rely on
  memory: MA's internals change often. Say which file and function you checked.
- Change guests, slots and the queue only under the one lock, and re-check inside it.
- Read a song's explicit marker before building its queue item; MA drops the details then.
- Put every user-facing text in strings.json or one text file per page.
- Write the test with the code. For a bug, write the failing test first.
- Run before saying something is done:
  uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run codespell

## Working style
- Small commits, one JBX item each: "JBX-13: request ledger".
- If the design is wrong or unclear, stop and tell me. Propose a new JD entry; do not
  quietly work around it.
- Never push, tag, publish a release, or submit to the catalog unless I ask.