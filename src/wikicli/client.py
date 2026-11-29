import html
import json
import os
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

HOST = os.environ.get("WIKI_HOST", "http://wiki-flux:8080")
BOOK = os.environ.get("WIKI_BOOK", "wikipedia")
CONTENT_ROOT = f"{HOST}/content/{BOOK}/"


def get(url):
    """Returns (bytes, final_url_after_redirects)."""
    with urlopen(url, timeout=15) as r:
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
    q = urlencode({"content": BOOK, "term": term})
    data, _ = get(f"{HOST}/suggest?{q}")
    return [
        (html.unescape(i["value"]), html.unescape(i["path"]))
        for i in json.loads(data)
        if i.get("path")
    ]


def search_page(term):
    q = urlencode({"content": BOOK, "pattern": term})
    return get(f"{HOST}/search?{q}")