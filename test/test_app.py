import asyncio
from io import StringIO

from rich.console import Console
from textual.widgets import OptionList, Static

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


def _references(app: WikiApp) -> str:
    console = Console(width=100, file=StringIO(), record=True)
    for option in app.query_one("#references", OptionList).options:
        console.print(option.prompt)
    return console.export_text()


def test_textual_app_composes_panels_and_starts_on_article():
    async def run_app():
        app = WikiApp(_article())
        async with app.run_test() as pilot:
            await pilot.pause()
            assert app.focused.id == "article"
            assert app.query_one("#title").content == "Example"
            assert app.query_one("#references", OptionList)
            assert app.query_one("#infobox-title").content == "Example details"
            assert app.query_one("#infobox")

    asyncio.run(run_app())


def test_references_follow_visible_article_and_infobox_rows():
    async def run_app():
        article = Article(
            title="Example",
            text="[1] article top\n"
            + "\n".join(f"Article line {line}" for line in range(50))
            + "\n[3] article bottom",
            links=[
                Link(1, "Article top", "Article_top"),
                Link(2, "Infobox top", "Infobox_top"),
                Link(3, "Article bottom", "Article_bottom"),
                Link(4, "Infobox bottom", "Infobox_bottom"),
            ],
            infobox=[
                InfoRow(RowKind.ROW, "First", "[2] infobox top"),
                *[
                    InfoRow(RowKind.ROW, f"Label {line}", f"Value {line}")
                    for line in range(30)
                ],
                InfoRow(RowKind.ROW, "Last", "[4] infobox bottom"),
            ],
        )
        app = WikiApp(article)
        async with app.run_test(size=(100, 18)) as pilot:
            await pilot.pause()
            references = _references(app)
            assert "Article top" in references
            assert "Infobox top" in references
            assert "Article bottom" not in references
            assert "Infobox bottom" not in references

            for _ in range(10):
                await pilot.press("pagedown")
            await pilot.pause()
            references = _references(app)
            assert "Article top" not in references
            assert "Infobox top" in references
            assert "Article bottom" in references
            assert "Infobox bottom" not in references

            await pilot.press("tab")
            for _ in range(10):
                await pilot.press("pagedown")
            await pilot.pause()
            references = _references(app)
            assert "Article bottom" in references
            assert "Infobox top" not in references
            assert "Infobox bottom" in references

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
            assert app.focused.id == "references"
            await pilot.press("tab")
            assert app.focused.id == "article"

    asyncio.run(run_app())


def test_textual_app_opens_selected_reference_and_goes_back():
    async def run_app():
        article = Article(
            "Example",
            "[1] first article\n[2] second article",
            [
                Link(1, "First article", "First_article"),
                Link(2, "Second article", "Second_article"),
            ],
        )
        linked_article = Article("Second article", "linked content", [])
        loaded_paths = []
        app = WikiApp(
            article,
            lambda path: loaded_paths.append(path) or linked_article,
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("tab")
            await pilot.press("tab")
            assert app.focused.id == "references"
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause(0.1)
            assert app.query_one("#title", Static).content == "Second article"
            assert loaded_paths == ["Second_article"]

            await pilot.press("b")
            await pilot.pause()
            assert app.query_one("#title", Static).content == "Example"

    asyncio.run(run_app())


def test_textual_app_reports_link_load_failure_without_leaving_article(monkeypatch):
    async def run_app():
        from urllib.error import URLError

        article = Article(
            "Example",
            "[1] unavailable article",
            [Link(1, "Unavailable article", "Unavailable_article")],
        )
        notifications = []

        def fail_to_load(_path):
            raise URLError("offline")

        app = WikiApp(article, fail_to_load)
        monkeypatch.setattr(
            app,
            "notify",
            lambda message, **_kwargs: notifications.append(message),
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("tab")
            await pilot.press("tab")
            await pilot.press("enter")
            await pilot.pause(0.1)
            assert app.query_one("#title", Static).content == "Example"
            assert not app.query_one("#references", OptionList).disabled
            assert any("Could not load linked article" in item for item in notifications)

    asyncio.run(run_app())
