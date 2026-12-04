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

    # === Layouts (Slots for panels) ====
        self.layout = Layout()
        self.article_layout = Layout(ratio=7)
        self.link_panel_slot = Layout()
        self.article_name_slot = Layout(size=3)
        self.article_content_slot = Layout(ratio=4)
        self.article_infobox_layout = Layout()
        self.article_infobox_title = Layout(size=3)
        self.article_infobox_slot = Layout()
        self.content_layout = Layout(ratio=6)

    # === Populate layout with the slots ====
        self.layout.split_column(self.article_name_slot, self.article_layout)
        self.article_layout.split_row(self.link_panel_slot, self.content_layout)
        self.content_layout.split_row(self.article_content_slot, self.article_infobox_layout)
        self.article_infobox_layout.split_column(self.article_infobox_title, self.article_infobox_slot)
    