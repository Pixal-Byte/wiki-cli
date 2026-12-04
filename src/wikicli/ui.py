from rich.box import ASCII2 as boxStyle
from rich.console import Group
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

# For debug
from .parse import Article, InfoRow, RowKind


class WikiLayout:
    def __init__(self, article: Article) -> None:
    # === Render Data ===
        self.article = article
        self.scroll_offset: int = 0

    # === Layouts (Slots for panels) ====
        self.layout = Layout()
        self.article_layout = Layout(ratio=7)
        self.link_panel_slot = Layout(renderable=self._make_link_panel())
        self.article_name_slot = Layout(size=3, renderable=self._make_name_panel())
        self.article_content_slot = Layout(ratio=4, renderable=self._make_content_panel())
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
        return Panel(Text(self.article.title, justify="center"), box=boxStyle)

    def _make_link_panel(self) -> Table:
        table = Table(box=boxStyle)
        table.add_column()
        for link in self.article.links:
            prettyfied_link_text = Text(link.text)
            prettyfied_link_number = Text(f"[{link.n}]")
            table.add_row(prettyfied_link_text, prettyfied_link_number)
        return table

    def _make_content_panel(self) -> Panel:
        text = Text(self.article.text)
        return Panel(text, box=boxStyle)

    def _make_infobox_title_panel(self):
        title_row = next((row for row in self.article.infobox if row.kind is RowKind.TITLE), None)
        if title_row is None or not title_row.label:
            return Panel("", box=boxStyle, subtitle="InfoBox", subtitle_align="left")
        return Panel(
            Text(title_row.label, justify="center"),
            box=boxStyle,
            title="InfoBox",
            title_align="left"
        )

    def _make_infobox_panel(self) -> Group:
        renderable_list = []
        for infoRow in self.article.infobox:
            if infoRow.kind is RowKind.TITLE:
                continue # Unused Row, _make_infobox_title_panel() uses it.
            if infoRow.kind is RowKind.ROW:
                if renderable_list and isinstance(renderable_list[-1], Table):
                    table = renderable_list[-1]
                    self._add_row_to_table(table, infoRow)
                else:
                    table = self._make_table()
                    renderable_list.append(table)
                    self._add_row_to_table(table, infoRow)
            if infoRow.kind is RowKind.HEADER:
                panel = Panel(
                    renderable=Text(
                        text=infoRow.label if infoRow.label else "",
                        justify="center",
                        style="Bold White"
                        ),
                    box=boxStyle
                )
                renderable_list.append(panel)
            if infoRow.kind is RowKind.FULL:
                values = infoRow.value.split(";")
                panel = Panel(
                    renderable=Text(
                        text="\n".join(values),
                        justify="center",
                    ),
                    box=boxStyle
                )
                renderable_list.append(panel)
        return Group(*renderable_list)

    def _make_table(self) -> Table:
        table = Table(box=boxStyle)
        table.add_column()
        return table

    def _add_row_to_table(self, table: Table, infoRow: InfoRow):
        table.add_row(
            Text(infoRow.label), # type: ignore
            Text(infoRow.value)
        )