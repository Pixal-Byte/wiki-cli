from typing import ClassVar

from rich.box import ASCII2
from rich.table import Table
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Static

from .parse import Article, RowKind


class WikiApp(App[None]):
    BINDINGS: ClassVar[list[Binding]] = [
        Binding("up", "scroll_up", show=False),
        Binding("down", "scroll_down", show=False),
        Binding("pageup", "page_up", show=False),
        Binding("pagedown", "page_down", show=False),
        Binding("tab", "switch_content_focus", show=False, priority=True),
    ]

    CSS = """
    Screen {
        layout: vertical;
    }

    #title {
        height: 3;
        border: solid yellow;
        content-align: center middle;
        text-style: bold;
    }

    #body {
        height: 1fr;
    }

    #references {
        width: 25%;
        border: solid cyan;
    }

    #content {
        width: 1fr;
    }

    #main-content {
        height: 1fr;
    }

    #article {
        width: 60%;
        border: solid green;
    }

    #infobox-container {
        width: 40%;
    }

    #infobox-title {
        height: 3;
        border: solid yellow;
        content-align: center middle;
    }

    #infobox {
        height: 1fr;
        border: solid blue;
    }
    """

    def __init__(self, article: Article) -> None:
        super().__init__()
        self.article = article

    def compose(self) -> ComposeResult:
        yield Static(self.article.title, id="title")
        with Horizontal(id="body"):
            yield Static(self._make_references(), id="references")
            with Vertical(id="content"), Horizontal(id="main-content"):
                with VerticalScroll(id="article"):
                    yield Static(self.article.text, markup=False)
                with Vertical(id="infobox-container"):
                    yield Static(self._infobox_title(), id="infobox-title")
                    with VerticalScroll(id="infobox"):
                        yield from self._make_infobox_widgets()

    def on_mount(self) -> None:
        self.query_one("#article", VerticalScroll).focus()

    def action_switch_content_focus(self) -> None:
        if self.focused is not None and self.focused.id == "article":
            self.query_one("#infobox", VerticalScroll).focus()
        else:
            self.query_one("#article", VerticalScroll).focus()

    def action_scroll_up(self) -> None:
        self._scroll_focused(-1)

    def action_scroll_down(self) -> None:
        self._scroll_focused(1)

    def action_page_up(self) -> None:
        self._scroll_focused(-self._page_size())

    def action_page_down(self) -> None:
        self._scroll_focused(self._page_size())

    def _scroll_focused(self, lines: int) -> None:
        focused = self.focused
        if isinstance(focused, VerticalScroll):
            focused.scroll_relative(y=lines, animate=False)

    def _page_size(self) -> int:
        focused = self.focused
        if isinstance(focused, VerticalScroll):
            return max(1, focused.size.height - 2)
        return 1

    def _make_references(self) -> Table:
        table = Table(box=ASCII2, expand=True)
        table.add_column("Reference", ratio=2, overflow="ellipsis")
        table.add_column("Ref-num", ratio=1)
        for link in self.article.links:
            table.add_row(Text(link.text), Text(f"[{link.n}]"))
        return table

    def _infobox_title(self) -> str:
        title_row = next(
            (row for row in self.article.infobox if row.kind is RowKind.TITLE),
            None,
        )
        return title_row.label if title_row and title_row.label else "InfoBox"

    def _make_infobox_widgets(self) -> list[Static]:
        widgets = []
        for row in self.article.infobox:
            if row.kind is RowKind.TITLE:
                continue
            if row.kind is RowKind.HEADER:
                text = Text(row.label or "", justify="center", style="bold white")
            elif row.kind is RowKind.FULL:
                text = Text("\n".join(row.value.split("; ")), justify="center")
            else:
                text = Text()
                text.append(f"{row.label or ''}: ", style="bold")
                text.append(row.value)
            widgets.append(Static(text, markup=False))
        return widgets
