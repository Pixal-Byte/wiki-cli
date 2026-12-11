from io import StringIO

from rich.console import Console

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
