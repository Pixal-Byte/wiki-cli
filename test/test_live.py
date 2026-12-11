from io import StringIO
from urllib.error import URLError

import pytest
from rich.console import Console

from wikicli import live
from wikicli.live import _LiveArticle
from wikicli.parse import Article, InfoRow, Link, RowKind


def _render(view: _LiveArticle, *, height: int = 18) -> str:
    Console(file=StringIO(), width=100, height=height).print(view.layout)
    view.update_references()
    output = StringIO()
    console = Console(file=output, record=True, width=100, height=height)
    console.print(view.layout)
    return console.export_text()


def test_live_article_scrolls_both_panes_to_proportional_endpoints():
    article = Article(
        "Example",
        "\n".join(f"Article line {line}" for line in range(50)),
        [],
        [
            InfoRow(RowKind.ROW, f"Label {line}", f"Value {line}")
            for line in range(20)
        ],
    )
    view = _LiveArticle(article)

    _render(view)

    assert view.article_view.max_offset > view.infobox_view.max_offset > 0
    article_max = view.article_view.max_offset
    infobox_max = view.infobox_view.max_offset
    halfway = max(article_max, infobox_max) // 2
    expected_position = halfway / max(article_max, infobox_max)
    view.scroll(halfway)
    _render(view)

    assert view.article_view.position == view.infobox_view.position == expected_position
    assert view.article_view.max_offset == article_max
    assert view.infobox_view.max_offset == infobox_max

    view.scroll(max(article_max, infobox_max))
    _render(view)

    assert view.article_view.position == view.infobox_view.position == 1
    assert view.article_view.max_offset == article_max
    assert view.infobox_view.max_offset == infobox_max


def test_live_references_follow_markers_visible_in_either_pane():
    article = Article(
        "Example",
        "[1] article top\n"
        + "\n".join(f"Article line {line}" for line in range(30))
        + "\n[2] article bottom",
        [
            Link(1, "A-top", "top"),
            Link(2, "A-bottom", "bottom"),
            Link(3, "I-top", "infobox-top"),
            Link(4, "I-bottom", "infobox-bottom"),
        ],
        [
            InfoRow(RowKind.ROW, "First", "[3] infobox top"),
            *[
                InfoRow(RowKind.ROW, f"Label {line}", f"Value {line}")
                for line in range(20)
            ],
            InfoRow(RowKind.ROW, "Last", "[4] infobox bottom"),
        ],
    )
    view = _LiveArticle(article)

    top = _render(view)
    assert "A-top" in top
    assert "I-top" in top
    assert "A-bottom" not in top
    assert "I-bottom" not in top

    view.scroll(max(view.article_view.max_offset, view.infobox_view.max_offset))
    bottom = _render(view)
    assert "A-top" not in bottom
    assert "I-top" not in bottom
    assert "A-bottom" in bottom
    assert "I-bottom" in bottom


def test_live_scroll_handles_empty_and_short_content():
    view = _LiveArticle(Article("Example", "", [], []))

    _render(view)
    view.scroll(1)
    _render(view)

    assert view.article_view.max_offset == 0
    assert view.infobox_view.max_offset == 0
    assert view.article_view.position == view.infobox_view.position == 0


def test_live_keyboard_controls_scroll_and_quit(monkeypatch):
    article = Article("Example", "article text", [], [])
    scrolls = []
    keys = iter(["up", "down", "pageup", "pagedown", "q"])

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def refresh(self):
            pass

    monkeypatch.setattr(live, "Live", FakeLive)
    monkeypatch.setattr(live, "_read_key", lambda: next(keys))
    monkeypatch.setattr(live._LiveArticle, "scroll", lambda self, n: scrolls.append(n))
    monkeypatch.setattr(live._LiveArticle, "page_size", lambda self: 7)

    live.run_live(article, lambda path: article, lambda answer, links: None)

    assert scrolls == [-1, 1, -7, 7]


def test_live_link_follow_and_back_restore_article_model(monkeypatch):
    first = Article("First", "first text", [Link(1, "Second", "second")], [])
    second = Article("Second", "second text", [], [])
    keys = iter(["f", "b", "q"])
    inputs = iter(["1"])
    displayed = []

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def refresh(self):
            pass

    create_view = live._LiveArticle

    def track_article(article):
        displayed.append(article)
        return create_view(article)

    monkeypatch.setattr(live, "Live", FakeLive)
    monkeypatch.setattr(live, "_read_key", lambda: next(keys))
    monkeypatch.setattr(live, "_LiveArticle", track_article)
    monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))

    live.run_live(
        first,
        lambda path: second,
        lambda answer, links: links[0].path if answer == "1" else None,
    )

    assert [article.title for article in displayed] == ["First", "Second", "First"]


def test_live_article_loading_errors_are_not_terminal_fallbacks(monkeypatch):
    article = Article("First", "first text", [Link(1, "Second", "second")], [])
    keys = iter(["f"])

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def refresh(self):
            pass

    monkeypatch.setattr(live, "Live", FakeLive)
    monkeypatch.setattr(live, "_read_key", lambda: next(keys))
    monkeypatch.setattr("builtins.input", lambda prompt: "1")

    with pytest.raises(URLError, match="network unavailable"):
        live.run_live(
            article,
            lambda path: (_ for _ in ()).throw(URLError("network unavailable")),
            lambda answer, links: links[0].path,
        )


def test_live_terminal_failures_are_wrapped_for_cli_fallback(monkeypatch):
    article = Article("Example", "article text", [], [])

    class BrokenLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def refresh(self):
            raise OSError("no terminal")

    monkeypatch.setattr(live, "Live", BrokenLive)

    with pytest.raises(live.LiveTerminalError, match="no terminal"):
        live.run_live(article, lambda path: article, lambda answer, links: None)
