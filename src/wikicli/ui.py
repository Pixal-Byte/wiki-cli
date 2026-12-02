
from rich.layout import Layout
from rich import print

layout = Layout()
detail_layout = Layout(ratio=7)

layout.split_column(
    Layout(name="Article_name"),
    detail_layout
)
detail_layout.split_row(
    Layout(name="link_panel"),
    Layout(name="content_panel", ratio=5)
)
detail_layout["content_panel"].split_row(
    Layout(name="Article_content", ratio=4),
    Layout(name="Article_summary")
)
print(layout)