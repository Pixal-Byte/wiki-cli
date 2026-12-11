import re
from collections.abc import Callable
from typing import ClassVar
from urllib.error import URLError

from rich.console import Console
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.message import Message
from textual import work
from textual.widgets import OptionList, Static

from .parse import Article, Link, RowKind


class ArticleLoaded(Message):
    def __init__(self, article: Article) -> None:
        super().__init__()
        self.article = article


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
        Binding("b", "go_back", show=False),
        Binding("backspace", "go_back", show=False),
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
        border: solid white;
    }

    #infobox-container {
        width: 40%;
    }

    #infobox-title {
        height: 3;
        border: solid gray;
        content-align: center middle;
    }

    #infobox {
        height: 1fr;
        border: solid cyan;
    }
    """

    def __init__(
        self,
        article: Article,
        load_article: Callable[[str], Article] | None = None,
    ) -> None:
        super().__init__()
        self.article = article
        self.load_article = load_article
        self._history: list[Article] = []
        self._visible_links: list[Link] = []
        self._rendered_lines: dict[tuple[str, int], tuple[str, ...]] = {}
        self._marker_pattern = re.compile(r"\[(\d+)\]")

    def compose(self) -> ComposeResult:
        yield Static(self.article.title, id="title")
        with Horizontal(id="body"):
            yield OptionList(id="references")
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
        focus_order = ("article", "infobox", "references")
        focused_id = self.focused.id if self.focused is not None else None
        try:
            next_index = (focus_order.index(focused_id) + 1) % len(focus_order)
        except ValueError:
            next_index = 0
        self.query_one(f"#{focus_order[next_index]}").focus()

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
        reference_list = self.query_one("#references", OptionList)
        selected_link = None
        if reference_list.highlighted is not None:
            highlighted = reference_list.highlighted
            if 0 <= highlighted < len(self._visible_links):
                selected_link = self._visible_links[highlighted]

        self._visible_links = [
            link for link in self.article.links if link.n in visible_numbers
        ]
        reference_list.clear_options()
        for link in self._visible_links:
            reference_list.add_option(Text(f"{link.text} [{link.n}]"))

        if self._visible_links:
            selected_index = next(
                (
                    index
                    for index, link in enumerate(self._visible_links)
                    if selected_link is not None and link.n == selected_link.n
                ),
                0,
            )
            reference_list.highlighted = selected_index
        else:
            reference_list.highlighted = None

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

    def on_option_list_option_selected(
        self, event: OptionList.OptionSelected
    ) -> None:
        if event.option_list.id != "references":
            return
        if event.option_index >= len(self._visible_links):
            return
        if self.load_article is None:
            self.notify("Link navigation is unavailable.", severity="error")
            return
        event.option_list.disabled = True
        self._load_link(self._visible_links[event.option_index].path)

    @work(thread=True)
    def _load_link(self, path: str) -> None:
        if self.load_article is None:
            return
        try:
            article = self.load_article(path)
        except URLError as error:
            self.call_from_thread(self._show_load_error, str(error))
        else:
            self.call_from_thread(self.post_message, ArticleLoaded(article))
        finally:
            self.call_from_thread(self._set_references_enabled, True)

    def _show_load_error(self, error: str) -> None:
        self.notify(f"Could not load linked article: {error}", severity="error")

    def _set_references_enabled(self, enabled: bool) -> None:
        self.query_one("#references", OptionList).disabled = not enabled

    async def on_article_loaded(self, message: ArticleLoaded) -> None:
        self._history.append(self.article)
        await self._show_article(message.article)

    async def action_go_back(self) -> None:
        if self._history:
            await self._show_article(self._history.pop())

    async def _show_article(self, article: Article) -> None:
        self.article = article
        self._rendered_lines.clear()
        self.query_one("#title", Static).update(article.title)
        self.query_one("#article-text", Static).update(article.text)
        self.query_one("#infobox-title", Static).update(self._infobox_title())
        infobox = self.query_one("#infobox", VerticalScroll)
        await infobox.remove_children()
        await infobox.mount_all(self._make_infobox_widgets())
        self.query_one("#article", VerticalScroll).focus()
        self.call_after_refresh(self._update_visible_references)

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
