import argparse
import os
import subprocess
import sys
from urllib.error import URLError

from . import client

try:
    from .app import WikiApp
except ImportError:
    WikiApp = None
from .live import LiveTerminalError, run_live
from .parse import RowKind, parse

TERMINAL_ERRORS = (OSError, UnicodeError)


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


def plain_text(article):
    infobox = []
    for row in article.infobox:
        if row.kind is RowKind.TITLE:
            infobox.extend(value for value in (row.label, row.value) if value)
        elif row.kind is RowKind.HEADER:
            if row.label:
                infobox.append(row.label)
        elif row.kind is RowKind.ROW:
            infobox.append(f"{row.label or ''}: {row.value}")
        elif row.kind is RowKind.FULL:
            infobox.extend(value for value in row.value.split("; ") if value)
    sections = ["\n".join(infobox), article.text]
    return "\n\n".join(section for section in sections if section)


def browse_plain(article):
    history = []
    while True:
        print(plain_text(article))
        try:
            answer = input("link number or text (b = back, enter = quit): ").strip()
        except EOFError:
            return
        if not answer or answer == "q":
            return
        if answer == "b":
            if history:
                article = history.pop()
            continue
        path = choose(answer, article.links)
        if path:
            history.append(article)
            article = to_article(client.fetch(path))
        elif answer:
            print(f"No link matched {answer!r}.", file=sys.stderr)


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
            if not (sys.stdin.isatty() and sys.stdout.isatty()):
                print(plain_text(article))
                return

            if WikiApp is None:
                print("WARN: Textual is unavailable; trying Rich.Live.", file=sys.stderr)
            else:
                try:
                    WikiApp(
                        article,
                        lambda path: to_article(client.fetch(path)),
                    ).run()
                    return
                except TERMINAL_ERRORS as error:
                    print(
                        f"WARN: Textual could not start ({error}); trying Rich.Live.",
                        file=sys.stderr,
                    )

            try:
                run_live(article, lambda path: to_article(client.fetch(path)), choose)
            except LiveTerminalError as error:
                print(
                    f"WARN: Rich.Live could not render ({error}); using plain text.",
                    file=sys.stderr,
                )
                browse_plain(article)
    except URLError as e:
        sys.exit(f"wiki: can't reach {client.HOST} ({e.reason})")


if __name__ == "__main__":
    main()