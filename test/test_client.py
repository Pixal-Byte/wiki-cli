import json
from urllib.error import HTTPError

from wikicli import client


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
    monkeypatch.setattr(client, "urlopen", lambda url, timeout: calls.append((url, timeout)) or Response())

    assert client.get("http://wiki.test/start") == (b"body", "http://wiki.test/final")
    assert calls == [("http://wiki.test/start", 15)]


def test_fetch_quotes_path_but_preserves_slashes(monkeypatch):
    monkeypatch.setattr(client, "CONTENT_ROOT", "http://wiki.test/content/book/")
    calls = []
    monkeypatch.setattr(client, "get", lambda url: calls.append(url) or (b"page", url))

    assert client.fetch("Some page/Part?") == (
        b"page",
        "http://wiki.test/content/book/Some%20page/Part%3F",
    )
    assert calls == ["http://wiki.test/content/book/Some%20page/Part%3F"]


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


def test_search_page_builds_encoded_query(monkeypatch):
    monkeypatch.setattr(client, "HOST", "http://wiki.test")
    monkeypatch.setattr(client, "BOOK", "wikipedia")
    calls = []
    monkeypatch.setattr(client, "get", lambda url: calls.append(url) or (b"results", url))

    assert client.search_page("A & B") == (
        b"results",
        "http://wiki.test/search?content=wikipedia&pattern=A+%26+B",
    )
    assert calls == ["http://wiki.test/search?content=wikipedia&pattern=A+%26+B"]
