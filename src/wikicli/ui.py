from collections.abc import Iterator

from rich.box import ASCII2 as boxStyle
from rich.console import Console, ConsoleOptions, Group
from rich.layout import Layout
from rich.panel import Panel
from rich.segment import Segment
from rich.table import Table
from rich.text import Text

from .parse import Article, InfoRow, RowKind


class _ScrollableText:
    def __init__(self, text: str) -> None:
        self.text = Text(text)
        self.scroll_offset = 0

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> Iterator[Segment]:
        lines = console.render_lines(self.text, options.update(height=None), pad=False)
        if options.height is None:
            visible_lines = lines
        else:
            max_offset = max(0, len(lines) - options.height)
            self.scroll_offset = min(self.scroll_offset, max_offset)
            visible_lines = lines[self.scroll_offset : self.scroll_offset + options.height]

        for index, line in enumerate(visible_lines):
            yield from line
            if index < len(visible_lines) - 1:
                yield Segment.line()


class WikiLayout:
    def __init__(self, article: Article) -> None:
    # === Render Data ===
        self.article = article
        self._content_view = _ScrollableText(article.text)
        self.MAX_INFOBOX_LABEL_WIDTH: int = 15

    # === Layouts (Slots for panels) ====
        self.layout = Layout()
        self.article_layout = Layout(ratio=7)
        self.link_panel_slot = Layout(renderable=self._make_link_panel())
        self.article_name_slot = Layout(size=3, renderable=self._make_name_panel())
        self.article_content_slot = Layout(ratio=2, renderable=self._make_content_panel())
        self.article_infobox_layout = Layout()
        self.article_infobox_title = Layout(size=3, renderable=self._make_infobox_title_panel())
        self.article_infobox_slot = Layout(renderable=self._make_infobox_panel())
        self.content_layout = Layout(ratio=6)

    # === Populate layout with the slots ====
        self.layout.split_column(self.article_name_slot, self.article_layout)
        self.article_layout.split_row(self.link_panel_slot, self.content_layout)
        self.content_layout.split_row(self.article_content_slot, self.article_infobox_layout)
        self.article_infobox_layout.split_column(self.article_infobox_title, self.article_infobox_slot)

    # === Builders ===
    def _make_name_panel(self) -> Panel:
        return Panel(
            Text(
                self.article.title, 
                justify="center",
                style="Bold"
            ), 
            box=boxStyle,
            border_style="Bold Yellow")

    def _make_link_panel(self) -> Table:
        table = Table(
            box=boxStyle, 
            expand=True,
            border_style="dim Cyan"
        )
        table.add_column(header="Refrence", ratio=2, overflow="ellipsis")
        table.add_column(header="Ref-num", ratio=1)
        for link in self.article.links:
            prettyfied_link_text = Text(link.text)
            prettyfied_link_number = Text(f"[{link.n}]")
            table.add_row(
                prettyfied_link_text, 
                prettyfied_link_number, 
                end_section=True,
            )
        return table

    def _make_content_panel(self) -> Panel:
        return Panel(self._content_view, box=boxStyle, expand=True)

    @property
    def scroll_offset(self) -> int:
        return self._content_view.scroll_offset

    def scroll_content(self, lines: int) -> None:
        self._content_view.scroll_offset = max(0, self.scroll_offset + lines)

    def _make_infobox_title_panel(self):
        title_row = next((row for row in self.article.infobox if row.kind is RowKind.TITLE), None)
        if title_row is None or not title_row.label:
            return Panel("", box=boxStyle, subtitle="InfoBox", subtitle_align="left")
        return Panel(
            Text(title_row.label, justify="center"),
            box=boxStyle,
            title="InfoBox",
            title_align="left",
            expand=True,
            border_style="Yellow"
        )

    def _make_infobox_panel(self) -> Group:
        label_w = max((len(r.label or "") for r in self.article.infobox if r.kind is RowKind.ROW), default=0)
        label_w = min(label_w, self.MAX_INFOBOX_LABEL_WIDTH)
        renderable_list = []
        for infoRow in self.article.infobox:
            if infoRow.kind is RowKind.TITLE:
                continue # Unused Row, _make_infobox_title_panel() uses it.
            if infoRow.kind is RowKind.ROW:
                if renderable_list and isinstance(renderable_list[-1], Table):
                    table = renderable_list[-1]
                    self._add_row_to_table(table, infoRow)
                else:
                    table = self._make_table(label_w)
                    renderable_list.append(table)
                    self._add_row_to_table(table, infoRow)
            if infoRow.kind is RowKind.HEADER:
                panel = Panel(
                    renderable=Text(
                        text=infoRow.label if infoRow.label else "",
                        justify="center",
                        style="Bold White",
                        ),
                    box=boxStyle,
                    expand=True,
                    border_style="Blue"
                )
                renderable_list.append(panel)
            if infoRow.kind is RowKind.FULL:
                values = infoRow.value.split(";")
                panel = Panel(
                    renderable=Text(
                        text="\n".join(values),
                        justify="center",
                    ),
                    box=boxStyle,
                    border_style="Blue"
                )
                renderable_list.append(panel)
        return Group(*renderable_list)

    def _make_table(self, width: int) -> Table:
        table = Table(
            box=boxStyle, 
            show_header=False, 
            show_footer=False, 
            expand=True,
            border_style="Blue"
            )
        table.add_column(overflow="ellipsis", width=width)
        table.add_column(ratio=1)
        return table

    def _add_row_to_table(self, table: Table, infoRow: InfoRow):
        table.add_row(
            Text(infoRow.label), # type: ignore
            Text(infoRow.value),
            end_section=True
        )