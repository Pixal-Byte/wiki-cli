import os
import re
import select
import sys
from collections.abc import Callable, Iterator

from rich.box import ASCII2
from rich.console import Console, ConsoleOptions
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.segment import Segment
from rich.table import Table
from rich.text import Text

from .parse import Article, Link, RowKind

_TERMINAL_ERRORS = (OSError, UnicodeError)


class LiveTerminalError(Exception):
    pass


class _ScrollableText:
    def __init__(self, text: str) -> None:
        self.text = Text(text)
        self.position = 0.0
        self.max_offset = 0
        self.viewport_height = 0
        self.visible_lines: tuple[str, ...] = ()

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> Iterator[Segment]:
        lines = console.render_lines(self.text, options.update(height=None), pad=False)
        self.viewport_height = (
            options.height if options.height is not None else len(lines)
        )
        self.max_offset = max(0, len(lines) - self.viewport_height)
        offset = round(self.position * self.max_offset)
        visible = lines[offset : offset + self.viewport_height]
        self.visible_lines = tuple(
            "".join(segment.text for segment in line) for line in visible
        )
        for index, line in enumerate(visible):
            yield from line
            if index < len(visible) - 1:
                yield Segment.line()


class _LiveArticle:
    def __init__(self, article: Article) -> None:
        self.article = article
        self.article_view = _ScrollableText(article.text)
        self.infobox_view = _ScrollableText(self._infobox_text(article))
        self.references = Layout()
        self.layout = Layout()
        title = Layout(
            Panel(Text(article.title, justify="center", style="bold"), box=ASCII2),
            size=3,
        )
        body = Layout()
        content = Layout()
        self.references.ratio = 1
        content.ratio = 3
        body.split_row(self.references, content)
        content.split_row(
            Layout(Panel(self.article_view, box=ASCII2), ratio=3),
            Layout(Panel(self.infobox_view, box=ASCII2), ratio=2),
        )
        self.layout.split_column(title, body)
        self.update_references()

    @staticmethod
    def _infobox_text(article: Article) -> str:
        lines = []
        for row in article.infobox:
            if row.kind is RowKind.TITLE:
                lines.extend(value for value in (row.label, row.value) if value)
            elif row.kind is RowKind.HEADER:
                if row.label:
                    lines.append(row.label)
            elif row.kind is RowKind.ROW:
                lines.append(f"{row.label or ''}: {row.value}")
            elif row.kind is RowKind.FULL:
                lines.extend(value for value in row.value.split("; ") if value)
        return "\n".join(lines)

    def scroll(self, lines: int) -> None:
        maximum = max(self.article_view.max_offset, self.infobox_view.max_offset)
        if maximum:
            position = self.article_view.position + lines / maximum
            self.article_view.position = self.infobox_view.position = min(
                1.0, max(0.0, position)
            )

    def page_size(self) -> int:
        return max(
            1,
            min(self.article_view.viewport_height, self.infobox_view.viewport_height) - 1,
        )

    def update_references(self) -> None:
        visible_numbers = set()
        for line in self.article_view.visible_lines + self.infobox_view.visible_lines:
            visible_numbers.update(int(number) for number in re.findall(r"\[(\d+)\]", line))
        table = Table(box=ASCII2, expand=True)
        table.add_column("Reference", ratio=2, overflow="ellipsis")
        table.add_column("Ref-num", ratio=1)
        for link in self.article.links:
            if link.n in visible_numbers:
                table.add_row(Text(link.text), Text(f"[{link.n}]"))
        self.references.update(Panel(table, title="References", box=ASCII2))


def _read_key() -> str:
    if os.name == "nt":
        import msvcrt

        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            return {
                "H": "up",
                "P": "down",
                "I": "pageup",
                "Q": "pagedown",
            }.get(msvcrt.getwch(), "")
        return "enter" if key in ("\r", "\n") else key.lower()

    import termios
    import tty

    stream = sys.stdin
    fd = stream.fileno()
    previous = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        key = os.read(fd, 1).decode("utf-8", errors="replace")
        if key == "\x1b":
            sequence = b""
            while select.select([fd], [], [], 0.05)[0]:
                sequence += os.read(fd, 1)
            return {
                b"\x1b[A": "up",
                b"\x1b[B": "down",
                b"\x1b[5~": "pageup",
                b"\x1b[6~": "pagedown",
            }.get(b"\x1b" + sequence, "")
        return "enter" if key in ("\r", "\n") else key.lower()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


def run_live(
    article: Article,
    load_article: Callable[[str], Article],
    choose_link: Callable[[str, list[Link]], str | None],
) -> None:
    history = []
    current = article
    while True:
        view = _LiveArticle(current)
        action = _show_live(view)
        if action == "quit":
            return

        if action == "back":
            if history:
                current = history.pop()
            continue

        try:
            answer = input("link number or text (blank = quit): ").strip()
        except EOFError:
            return
        except _TERMINAL_ERRORS as error:
            raise LiveTerminalError(str(error)) from error
        if not answer or answer == "q":
            return
        path = choose_link(answer, current.links)
        if path:
            history.append(current)
            current = load_article(path)
        else:
            print(f"No link matched {answer!r}.", file=sys.stderr)


def _show_live(view: _LiveArticle) -> str:
    try:
        with Live(view.layout, screen=True, auto_refresh=False) as live:
            live.refresh()
            view.update_references()
            live.refresh()
            while True:
                key = _read_key()
                if key in ("up", "down", "pageup", "pagedown"):
                    amount = 1 if key in ("up", "down") else view.page_size()
                    view.scroll(-amount if key in ("up", "pageup") else amount)
                    live.refresh()
                    view.update_references()
                    live.refresh()
                elif key == "f":
                    return "follow"
                elif key == "b":
                    return "back"
                elif key in ("q", "enter"):
                    return "quit"
    except _TERMINAL_ERRORS as error:
        raise LiveTerminalError(str(error)) from error
