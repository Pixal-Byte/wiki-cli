import html
import json
import os
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BACKEND = os.environ.get("WIKI_BACKEND", "wikipedia").strip().lower()
if BACKEND not in {"wikipedia", "kiwix"}:
    raise ValueError("WIKI_BACKEND must be 'wikipedia' or 'kiwix'")
if BACKEND == "wikipedia":
    HOST = "https://en.wikipedia.org"
    BOOK = os.environ.get("WIKI_BOOK", "wikipedia")
else:
    HOST = os.environ.get("WIKI_HOST")
    BOOK = os.environ.get("WIKI_BOOK")
    if not HOST or not HOST.strip() or not BOOK or not BOOK.strip():
        raise ValueError(
            "WIKI_HOST and WIKI_BOOK must be set when WIKI_BACKEND=kiwix"
        )
CONTENT_ROOT = (
    f"{HOST}/wiki/"
    if BACKEND == "wikipedia"
    else f"{HOST}/content/{BOOK}/"
)


def get(url):
    """Returns (bytes, final_url_after_redirects)."""
    request = Request(
        url,
        headers={"User-Agent": "WikiCLI/1.0 (https://github.com/Pixal-Byte/wiki-cli)"},
    )
    with urlopen(request, timeout=15) as r:
        return r.read(), r.geturl()


def fetch(path):
    return get(CONTENT_ROOT + quote(path, safe="/"))


def direct(term):
    """Try the title as an article path; None if there's no such article."""
    for t in dict.fromkeys([term, term[:1].upper() + term[1:]]):
        try:
            return fetch(t.replace(" ", "_"))
        except HTTPError as e:
            if e.code != 404:
                raise
    return None


def suggest(term):
    if BACKEND == "wikipedia":
        q = urlencode(
            {
                "action": "query",
                "list": "search",
                "srsearch": term,
                "srlimit": 10,
                "format": "json",
            }
        )
        data, _ = get(f"{HOST}/w/api.php?{q}")
        payload = json.loads(data)
        if "error" in payload:
            info = payload["error"].get("info", "unknown API error")
            raise ValueError(f"Wikipedia suggestions failed: {info}")
        try:
            results = payload["query"]["search"]
        except (KeyError, TypeError) as error:
            raise ValueError("Invalid response from Wikipedia search API") from error
        return [
            (title, title.replace(" ", "_"))
            for title in (html.unescape(result["title"]) for result in results)
        ]

    q = urlencode({"content": BOOK, "term": term})
    data, _ = get(f"{HOST}/suggest?{q}")
    return [
        (html.unescape(i["value"]), html.unescape(i["path"]))
        for i in json.loads(data)
        if i.get("path")
    ]


def search_page(term):
    if BACKEND == "wikipedia":
        q = urlencode(
            {
                "action": "query",
                "list": "search",
                "srsearch": term,
                "srlimit": 10,
                "format": "json",
            }
        )
        data, _ = get(f"{HOST}/w/api.php?{q}")
        payload = json.loads(data)
        if "error" in payload:
            info = payload["error"].get("info", "unknown API error")
            raise ValueError(f"Wikipedia search failed: {info}")
        try:
            results = payload["query"]["search"]
        except (KeyError, TypeError) as error:
            raise ValueError("Invalid response from Wikipedia search API") from error
        items = "".join(
            f'<li><a href="/wiki/{quote(title.replace(" ", "_"), safe="/")}">'
            f"{html.escape(title)}</a></li>"
            for title in (result["title"] for result in results)
        )
        page = (
            "<html><body><h1>Search results for "
            + html.escape(term)
            + "</h1><ol>"
            + items
            + "</ol></body></html>"
        )
        return page.encode(), CONTENT_ROOT

    q = urlencode({"content": BOOK, "pattern": term})
    return get(f"{HOST}/search?{q}")
