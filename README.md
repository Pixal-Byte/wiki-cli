# WikiCLI

WikiCLI (`wikicli`) is a command-line Wikipedia client for browsing and viewing articles.

## Requirements

- Python 3.10 or newer

## Installation

Clone the repository and install it locally:

```bash
git clone https://github.com/Pixal-Byte/wiki-cli.git
cd wiki-client
pip install -e .
```

After installation, run the application with:

```bash
wiki
```

## Dependencies

The project dependencies are declared in `pyproject.toml`:

- [Rich](https://rich.readthedocs.io/) — terminal formatting and display
- [Textual](https://textual.textualize.io/) — terminal user interface framework
- [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) — HTML parsing
- [pypandoc_binary](https://pypi.org/project/pypandoc-binary/) — Pandoc-based document conversion

## Article backend

WikiCLI reads English Wikipedia by default. To use a Kiwix server instead, set
`WIKI_BACKEND=kiwix`; `WIKI_HOST` and `WIKI_BOOK` configure its server and book
(defaulting to `http://wiki-flux:8080` and `wikipedia`).

## Development

Create an isolated environment and install the project in editable mode:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## License

See the repository [license](/LICENSE).
