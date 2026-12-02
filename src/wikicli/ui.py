
from rich.panel import Panel
from rich.layout import Layout
from rich import print

class WikiLayout:
# === Render Data ===
    name: str

# === Panels (Data slots) ===


# === Layouts (Slots for panels) ====
    layout = Layout()
    article_layout = Layout(ratio=7)
    link_panel_slot = Layout()
    article_name_slot = Layout(minimum_size=3)
    article_content_slot = Layout(ratio=4)
    article_details_slot = Layout()
    content_layout = Layout(ratio=6)

# === Populate layout with the slots ====
    layout.split_column(article_name_slot, article_layout)
    article_layout.split_row(link_panel_slot, content_layout)
    content_layout.split_row(article_content_slot, article_details_slot)