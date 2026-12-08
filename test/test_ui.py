from rich.console import Console

from wikicli.parse import Article
from wikicli.ui import WikiLayout, _ScrollableText


def _render_lines(view: _ScrollableText, *, width: int = 12, height: int | None = 2):
    console = Console(width=width)
    options = console.options.update(width=width, height=height)
    rows = console.render_lines(view, options, pad=False)
    return ["".join(segment.text for segment in row).strip() for row in rows]


def test_scrollable_text_limits_height_and_scrolls_content():
    view = _ScrollableText("one two three four five six seven eight")

    top = _render_lines(view)
    view.scroll_offset = 1
    scrolled = _render_lines(view)

    assert len(top) == 2
    assert len(scrolled) == 2
    assert top != scrolled


def test_scrollable_text_clamps_offset_to_last_viewport():
    view = _ScrollableText("one two three four five six seven eight")
    total_lines = len(_render_lines(view, height=None))
    view.scroll_offset = total_lines + 10

    _render_lines(view)

    assert view.scroll_offset == max(0, total_lines - 2)


def test_wiki_layout_scroll_content_keeps_offset_nonnegative():
    layout = WikiLayout(Article("Example", "article text", [], []))

    layout.scroll_content(2)
    assert layout.scroll_offset == 2

    layout.scroll_content(-10)
    assert layout.scroll_offset == 0
