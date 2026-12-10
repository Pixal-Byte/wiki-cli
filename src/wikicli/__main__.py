import argparse
import os
import subprocess
import sys
from urllib.error import URLError

from rich import print as rprint

from . import client

try:
    from .app import WikiApp
except ImportError:
    print("WARN: Textual is unavailable or disabled.")
from .parse import parse
from .ui import WikiLayout


def to_article(got):
    data, url = got
    return parse(data, url, client.CONTENT_ROOT)


def page(text):
    if not sys.stdout.isatty():
        print(text)
        return
    p = subprocess.Popen(os.environ.get("PAGER", "less -R"),
                        shell=True, stdin=subprocess.PIPE, text=True)
    try:
        p.communicate(text)
    except BrokenPipeError:
        pass


def pick(hits):
    if not hits:
        sys.exit("wiki: nothing found")
    if len(hits) == 1:
        return hits[0][1]
    for n, (title, _) in enumerate(hits, 1):
        print(f"{n:2}) {title}", file=sys.stderr)
    try:
        return hits[int(input("number: ")) - 1][1]
    except (ValueError, IndexError, EOFError):
        sys.exit("wiki: cancelled")


def load(term):
    got = client.direct(term)
    if got is None:
        got = client.fetch(pick(client.suggest(term)))
    return to_article(got)


def choose(answer, links):
    """A link number, or part of a link's text. Returns a path or None."""
    if answer.isdigit():
        n = int(answer)
        return links[n - 1].path if 1 <= n <= len(links) else None
    hits = [l for l in links if answer.lower() in l.text.lower()]
    if len(hits) == 1:
        return hits[0].path
    for l in hits[:10]:
        print(f"{l.n:3}) {l.text}", file=sys.stderr)
    return None


def browse(article):
    history = []
    while True:
        page(article.text)
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            return
        ans = input("link number or text (b = back, enter = quit): ").strip()
        if not ans:
            return
        if ans == "b":
            if history:
                article = history.pop()
            continue
        path = choose(ans, article.links)
        if path:
            history.append(article)
            article = to_article(client.fetch(path))


def main():
    ap = argparse.ArgumentParser(prog="wiki", description="Read Wikipedia in your pager")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("-l", "--list", action="store_true", help="list matching titles")
    mode.add_argument("-s", "--search", action="store_true", help="full-text search")
    ap.add_argument("query", nargs="+", help="article title or search terms")
    args = ap.parse_args()
    term = " ".join(args.query)

    try:
        if args.list:
            for title, _ in client.suggest(term):
                print(title)
        elif args.search:
            browse(to_article(client.search_page(term)))
        else:
            article = load(term)
            if sys.stdin.isatty() and sys.stdout.isatty():
                WikiApp(article).run()
            else: # To-do #4
                layout = WikiLayout(article)
                rprint(layout.layout)
    except URLError as e:
        sys.exit(f"wiki: can't reach {client.HOST} ({e.reason})")


if __name__ == "__main__":
    main()