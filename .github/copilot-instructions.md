# WikiCLI repository instructions

## Project setup

- Python 3.10+ is required.
- The package uses a `src/` layout and is built with Hatchling.
- Install in editable mode with `python -m pip install -e .`.
- The repository uses the `wiki` console script defined in `pyproject.toml`; it calls `wikicli.__main__:main`.
- Activate the existing virtual environment, when present, with `source .venv/bin/activate`.

## Build, checks, and running

- Run the CLI: `wiki`
- Run through the module: `python -m wikicli`
- Debug or invoke a sample article:
  - `wiki Germany`
  - `wiki --list Germany`
  - `wiki --search Germany`
- Compile-check the package: `python -m compileall -q src`
- No test suite or test configuration is currently present, so there is no repository-specific command for a single test.
- Ruff cache data exists locally, but Ruff is not declared in `pyproject.toml` or `requirements-dev.txt`. If Ruff is installed, `ruff check src` is the direct lint command; otherwise do not add it as a dependency unless dependency tooling is being changed.
- `requirements-dev.txt` is a pinned environment snapshot, not a declared development extras list. Prefer `pyproject.toml` when dependencies change.

## Runtime configuration

- `WIKI_HOST` selects the Kiwix server; it defaults to `http://wiki-flux:8080`.
- `WIKI_BOOK` selects the content book; it defaults to `wikipedia`.
- `PAGER` controls the pager used for interactive article browsing; the code otherwise defaults to `less -R`.
- The host and book are also used to form `CONTENT_ROOT` as `{WIKI_HOST}/content/{WIKI_BOOK}/`.

## Architecture

The application has a simple pipeline:

1. `src/wikicli/__main__.py` defines argument parsing and the three CLI modes.
2. `src/wikicli/client.py` talks to Kiwix-serve over `urllib`: direct title lookup, suggestions, full-text search, and article HTML fetching.
3. `src/wikicli/parse.py` converts fetched HTML into the `Article` model. It removes page noise, extracts infobox rows, converts the remaining HTML to plain text with Pandoc, and resolves internal links.
4. `src/wikicli/ui.py` renders a Rich `Layout` and associated panels/tables from the parsed `Article`.

CLI mode behavior:

- Default mode tries a direct article title lookup, then suggestion selection if direct lookup fails, and renders the Rich layout.
- `--list` prints matching titles and does not fetch article content.
- `--search` performs a full-text search and enters the terminal pager/browser loop.

Network failures are surfaced in `main()`; `client.py` uses `urllib.request.urlopen(..., timeout=15)`.

## Parsing and rendering conventions

- Keep HTML-to-text and link extraction in `parse.py`; keep HTTP/API behavior in `client.py`.
- Internal links are paths relative to `CONTENT_ROOT`. `_internal_path()` rejects fragments, external URLs, and `I/` image paths.
- Duplicate article links share one displayed number. Link numbers are assigned by first occurrence in document order.
- `parse()` mutates the BeautifulSoup tree while removing `JUNK` and extracting the infobox. Changes to article presentation should preserve this separation: infobox-specific data becomes `InfoRow` values, while article text remains plain text.
- `Article`, `Link`, `InfoRow`, and `RowKind` are the shared parsed data types used by both the pager/browser and Rich UI paths.
- Rich rendering belongs to `WikiLayout`; avoid embedding HTML parsing or network calls in `ui.py`.
- The interactive pager/browser checks `sys.stdin.isatty()` and `sys.stdout.isatty()` and prints plain text for non-terminal output.
