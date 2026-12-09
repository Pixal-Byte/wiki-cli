import asyncio

from wikicli.app import WikiApp
from wikicli.parse import Article, InfoRow, Link, RowKind


def _article() -> Article:
    return Article(
        title="Example",
        text="\n".join(f"Article line {line}" for line in range(100)),
        links=[Link(1, "Reference", "Reference")],
        infobox=[
            InfoRow(RowKind.TITLE, "Example details", ""),
            *[
                InfoRow(RowKind.ROW, f"Label {line}", f"Value {line}")
                for line in range(100)
            ],
        ],
    )


def test_textual_app_composes_panels_and_starts_on_article():
    async def run_app():
        app = WikiApp(_article())
        async with app.run_test() as pilot:
            await pilot.pause()
            assert app.focused.id == "article"
            assert app.query_one("#title").content == "Example"
            assert app.query_one("#references")
            assert app.query_one("#infobox-title").content == "Example details"
            assert app.query_one("#infobox")

    asyncio.run(run_app())


def test_textual_app_switches_focus_and_scrolls_focused_viewport():
    async def run_app():
        app = WikiApp(_article())
        async with app.run_test() as pilot:
            article = app.query_one("#article")
            infobox = app.query_one("#infobox")

            await pilot.press("down")
            assert article.scroll_y > 0

            await pilot.press("tab")
            assert app.focused.id == "infobox"
            await pilot.press("pagedown")
            assert infobox.scroll_y > 0

            await pilot.press("tab")
            assert app.focused.id == "article"

    asyncio.run(run_app())
