import re
from collections.abc import Callable
from typing import ClassVar

from rich.box import ASCII2
from rich.console import Console
from rich.table import Table
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.widgets import Static

from .parse import Article, RowKind


class ReferenceViewport(VerticalScroll):
    def __init__(
        self,
        *children,
        on_scroll: Callable[[], None],
        **kwargs,
    ) -> None:
        self._on_scroll = on_scroll
        super().__init__(*children, **kwargs)

    def watch_scroll_y(self, old_value: float, new_value: float) -> None:
        super().watch_scroll_y(old_value, new_value)
        if self.is_mounted:
            self.call_after_refresh(self._on_scroll)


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
        self._rendered_lines: dict[tuple[str, int], tuple[str, ...]] = {}
        self._marker_pattern = re.compile(r"\[(\d+)\]")

    def compose(self) -> ComposeResult:
        yield Static(self.article.title, id="title")
        with Horizontal(id="body"):
            yield Static(self._make_references(set()), id="references")
            with Vertical(id="content"), Horizontal(id="main-content"):
                with ReferenceViewport(
                    id="article",
                    on_scroll=self._update_visible_references,
                ):
                    yield Static(self.article.text, id="article-text", markup=False)
                with Vertical(id="infobox-container"):
                    yield Static(self._infobox_title(), id="infobox-title")
                    with ReferenceViewport(
                        id="infobox",
                        on_scroll=self._update_visible_references,
                    ):
                        yield from self._make_infobox_widgets()

    def on_mount(self) -> None:
        self.query_one("#article", VerticalScroll).focus()
        self.call_after_refresh(self._update_visible_references)

    def on_resize(self, event: Resize) -> None:
        self._rendered_lines.clear()
        self.call_after_refresh(self._update_visible_references)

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

    def _update_visible_references(self) -> None:
        visible_numbers = self._visible_link_numbers()
        self.query_one("#references", Static).update(
            self._make_references(visible_numbers)
        )

    def _visible_link_numbers(self) -> set[int]:
        visible_numbers = set()
        for viewport_id in ("article", "infobox"):
            viewport = self.query_one(f"#{viewport_id}", VerticalScroll)
            visible_region = viewport.content_region
            for widget in viewport.children:
                if not isinstance(widget, Static):
                    continue
                visible_top = max(visible_region.y, widget.region.y)
                visible_bottom = min(visible_region.bottom, widget.region.bottom)
                if visible_top >= visible_bottom:
                    continue

                lines = self._get_rendered_lines(widget)
                start = visible_top - widget.region.y
                end = visible_bottom - widget.region.y
                for line in lines[start:end]:
                    visible_numbers.update(
                        int(number)
                        for number in self._marker_pattern.findall(line)
                    )
        return visible_numbers

    def _get_rendered_lines(self, widget: Static) -> tuple[str, ...]:
        width = widget.size.width
        if width <= 0 or widget.id is None:
            return ()

        cache_key = (widget.id, width)
        if cache_key not in self._rendered_lines:
            content = widget.content
            renderable = Text(content) if isinstance(content, str) else content
            console = Console(width=width, markup=False, highlight=False)
            options = console.options.update(width=width, height=None)
            rendered = console.render_lines(renderable, options, pad=False) # type: ignore
            self._rendered_lines[cache_key] = tuple(
                "".join(segment.text for segment in line) for line in rendered
            )
        return self._rendered_lines[cache_key]

    def _make_references(self, visible_numbers: set[int]) -> Table:
        table = Table(box=ASCII2, expand=True)
        table.add_column("Reference", ratio=2, overflow="ellipsis")
        table.add_column("Ref-num", ratio=1)
        for link in self.article.links:
            if link.n in visible_numbers:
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
        for index, row in enumerate(self.article.infobox):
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
            widgets.append(Static(text, id=f"infobox-row-{index}", markup=False))
        return widgets
