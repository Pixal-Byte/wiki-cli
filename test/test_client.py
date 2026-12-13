import importlib
import json
from urllib.error import HTTPError

import pytest

from wikicli import client


def test_backend_configuration_defaults_to_wikipedia_and_supports_kiwix(monkeypatch):
    with monkeypatch.context() as config:
        config.delenv("WIKI_BACKEND", raising=False)
        config.setenv("WIKI_HOST", "http://kiwix.test")
        config.setenv("WIKI_BOOK", "custom")
        importlib.reload(client)

        assert client.BACKEND == "wikipedia"
        assert client.CONTENT_ROOT == "https://en.wikipedia.org/wiki/"

        config.setenv("WIKI_BACKEND", "kiwix")
        importlib.reload(client)

        assert client.HOST == "http://kiwix.test"
        assert client.CONTENT_ROOT == "http://kiwix.test/content/custom/"

    importlib.reload(client)


@pytest.mark.parametrize(
    ("host", "book"),
    [
        (None, "custom"),
        ("http://kiwix.test", None),
        ("", "custom"),
        ("http://kiwix.test", " "),
    ],
)
def test_kiwix_requires_host_and_book(monkeypatch, host, book):
    with monkeypatch.context() as config:
        config.setenv("WIKI_BACKEND", "kiwix")
        if host is None:
            config.delenv("WIKI_HOST", raising=False)
        else:
            config.setenv("WIKI_HOST", host)
        if book is None:
            config.delenv("WIKI_BOOK", raising=False)
        else:
            config.setenv("WIKI_BOOK", book)

        with pytest.raises(ValueError, match="WIKI_HOST and WIKI_BOOK"):
            importlib.reload(client)

    importlib.reload(client)


def test_get_returns_body_and_final_url(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"body"

        def geturl(self):
            return "http://wiki.test/final"

    calls = []
    monkeypatch.setattr(
        client,
        "urlopen",
        lambda request, timeout: calls.append((request, timeout)) or Response(),
    )

    assert client.get("http://wiki.test/start") == (b"body", "http://wiki.test/final")
    request, timeout = calls[0]
    assert request.full_url == "http://wiki.test/start"
    assert request.get_header("User-agent").startswith("WikiCLI/")
    assert timeout == 15


def test_fetch_quotes_path_but_preserves_slashes(monkeypatch):
    monkeypatch.setattr(client, "CONTENT_ROOT", "http://wiki.test/content/book/")
    calls = []
    monkeypatch.setattr(client, "get", lambda url: calls.append(url) or (b"page", url))

    assert client.fetch("Some page/Part?") == (
        b"page",
        "http://wiki.test/content/book/Some%20page/Part%3F",
    )
    assert calls == ["http://wiki.test/content/book/Some%20page/Part%3F"]


def test_fetch_uses_wikipedia_article_root(monkeypatch):
    monkeypatch.setattr(client, "CONTENT_ROOT", "https://en.wikipedia.org/wiki/")
    calls = []
    monkeypatch.setattr(client, "get", lambda url: calls.append(url) or (b"page", url))

    assert client.fetch("Some_page/Part") == (
        b"page",
        "https://en.wikipedia.org/wiki/Some_page/Part",
    )
    assert calls == ["https://en.wikipedia.org/wiki/Some_page/Part"]


def test_direct_retries_title_with_initial_capital_and_deduplicates(monkeypatch):
    attempts = []

    def fetch(path):
        attempts.append(path)
        if path == "article_name":
            raise HTTPError(path, 404, "missing", None, None)
        return b"found", path

    monkeypatch.setattr(client, "fetch", fetch)

    assert client.direct("article name") == (b"found", "Article_name")
    assert attempts == ["article_name", "Article_name"]

    attempts.clear()
    monkeypatch.setattr(client, "fetch", lambda path: attempts.append(path) or (b"found", path))
    assert client.direct("Article") == (b"found", "Article")
    assert attempts == ["Article"]


def test_direct_propagates_http_errors_other_than_not_found(monkeypatch):
    monkeypatch.setattr(
        client,
        "fetch",
        lambda path: (_ for _ in ()).throw(HTTPError(path, 500, "failure", None, None)),
    )

    try:
        client.direct("Article")
    except HTTPError as error:
        assert error.code == 500
    else:
        raise AssertionError("expected HTTPError")


def test_suggest_decodes_results_and_omits_missing_paths(monkeypatch):
    monkeypatch.setattr(client, "BACKEND", "kiwix")
    monkeypatch.setattr(client, "HOST", "http://wiki.test")
    monkeypatch.setattr(client, "BOOK", "my book")
    calls = []
    payload = [
        {"value": "A &amp; B", "path": "A_%26_B"},
        {"value": "No path"},
        {"value": "Plain", "path": "Plain"},
    ]
    monkeypatch.setattr(client, "get", lambda url: calls.append(url) or (json.dumps(payload).encode(), ""))

    assert client.suggest("A & B") == [("A & B", "A_%26_B"), ("Plain", "Plain")]
    assert calls == ["http://wiki.test/suggest?content=my+book&term=A+%26+B"]


def test_suggest_queries_wikipedia_and_returns_decoded_titles_and_paths(monkeypatch):
    monkeypatch.setattr(client, "BACKEND", "wikipedia")
    monkeypatch.setattr(client, "HOST", "https://en.wikipedia.org")
    calls = []
    response = {"query": {"search": [{"title": "Caf\u00e9 &amp; Books"}]}}
    monkeypatch.setattr(
        client,
        "get",
        lambda url: calls.append(url) or (json.dumps(response).encode(), url),
    )

    assert client.suggest("Caf\u00e9 & Books") == [
        ("Caf\u00e9 & Books", "Caf\u00e9_&_Books")
    ]
    assert calls == [
        "https://en.wikipedia.org/w/api.php?action=query&list=search"
        "&srsearch=Caf%C3%A9+%26+Books&srlimit=10&format=json"
    ]


def test_search_page_builds_encoded_query(monkeypatch):
    monkeypatch.setattr(client, "BACKEND", "kiwix")
    monkeypatch.setattr(client, "HOST", "http://wiki.test")
    monkeypatch.setattr(client, "BOOK", "wikipedia")
    calls = []
    monkeypatch.setattr(client, "get", lambda url: calls.append(url) or (b"results", url))

    assert client.search_page("A & B") == (
        b"results",
        "http://wiki.test/search?content=wikipedia&pattern=A+%26+B",
    )
    assert calls == ["http://wiki.test/search?content=wikipedia&pattern=A+%26+B"]


def test_search_page_queries_wikipedia_and_returns_linked_results(monkeypatch):
    monkeypatch.setattr(client, "BACKEND", "wikipedia")
    monkeypatch.setattr(client, "HOST", "https://en.wikipedia.org")
    monkeypatch.setattr(client, "CONTENT_ROOT", "https://en.wikipedia.org/wiki/")
    calls = []
    response = {
        "query": {
            "search": [
                {"title": "A & B"},
                {"title": "Some/Article"},
            ]
        }
    }
    monkeypatch.setattr(
        client,
        "get",
        lambda url: calls.append(url) or (json.dumps(response).encode(), url),
    )

    page, base_url = client.search_page("A & B")

    assert calls == [
        "https://en.wikipedia.org/w/api.php?action=query&list=search"
        "&srsearch=A+%26+B&srlimit=10&format=json"
    ]
    assert base_url == "https://en.wikipedia.org/wiki/"
    assert b"<h1>Search results for A &amp; B</h1>" in page
    assert b'href="/wiki/A_%26_B">A &amp; B</a>' in page
    assert b'href="/wiki/Some/Article">Some/Article</a>' in page


def test_search_page_surfaces_wikipedia_api_errors(monkeypatch):
    monkeypatch.setattr(client, "BACKEND", "wikipedia")
    monkeypatch.setattr(client, "HOST", "https://en.wikipedia.org")
    monkeypatch.setattr(
        client,
        "get",
        lambda url: (b'{"error":{"info":"search unavailable"}}', url),
    )

    with pytest.raises(ValueError, match="Wikipedia search failed: search unavailable"):
        client.search_page("query")
