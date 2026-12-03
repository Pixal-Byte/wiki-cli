"""HTML (from kiwix-serve) -> plain text with numbered links."""
import pypandoc
from dataclasses import dataclass
from urllib.parse import unquote, urldefrag, urljoin
from enum import Enum, auto

from bs4 import BeautifulSoup
from bs4 import Tag

# noise in a text reader; trim this list if it eats too much
JUNK = [
    "style",
    "script", 
    "sup.reference", 
    ".mw-editsection", 
    ".navbox", 
    '[style*="display:none"]', 
    '[style*="display: none"]', 
    ".geo-nondefault", 
    ".infobox-image"
]
_CLEAN = str.maketrans({
    "\xa0": " "
})

class RowKind(Enum):
    TITLE = auto()
    HEADER = auto()
    ROW = auto()
    FULL = auto()

@dataclass
class Link:
    n: int
    text: str
    path: str  # article path, relative to /content/<book>/

@dataclass
class InfoRow:
    kind: RowKind
    label: str | None
    value: str


@dataclass
class Article:
    title: str
    text: str
    links: list[Link]
    infobox_title: str | None
    infobox: list[InfoRow]


def _internal_path(href, base_url, content_root):
    """Article path for an internal link, or None to skip it."""
    if not href or href.startswith("#"):
        return None
    full, _ = urldefrag(urljoin(base_url, href))
    if not full.startswith(content_root):
        return None  # external site
    path = unquote(full[len(content_root):])
    if not path or path.startswith("I/"):  # skip images
        return None
    return path

def _clean_cell(cell: Tag) -> list[str]:
    for br in cell.find_all("br"):
        br.replace_with("\n")
    for span in cell.find_all("span"):
        span.append("\n")
    for el in cell.find_all(["li", "div"]):
        el.append("\n")
    for sup in cell.find_all("sup"):
        sup.replace_with("^" + sup.get_text())
    text = cell.get_text().translate(_CLEAN)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    lines = [line.strip() for line in text.split("\n")]
    return [line for line in lines if line]

def _parse_infobox(box) -> tuple[str | None, list[InfoRow]]:
    title = None
    rows = []
    for tr in box.find_all("tr"):
        th = tr.find("th")
        td = tr.find("td")
        classes = (th.get("class") or []) if th else []
        if not th and not td:
            continue
        if "infobox-above" in classes:
            if th is not None:
                try:
                    cleaned_cell = _clean_cell(th)
                    title = cleaned_cell[0]
                    subtitle = cleaned_cell[1]
                    row = InfoRow(RowKind.TITLE,title, subtitle)
                    rows.append(row)
                except IndexError:
                    row = InfoRow(RowKind.TITLE, title, "")
                    rows.append(row)
        elif "infobox-header" in classes:
            cleaned_cell = _clean_cell(th)
            row = InfoRow(RowKind.HEADER, cleaned_cell[0], "")
            rows.append(row)
        elif "infobox-label" in classes and td:
            cleaned_th = _clean_cell(th)
            cleaned_td = _clean_cell(td)
            row = InfoRow(RowKind.ROW, cleaned_th[0], cleaned_td[0])
            rows.append(row)
        elif td and "infobox-full-data" in (td.get("class") or []):
            try:
                cleaned_cell = _clean_cell(td)
                row = InfoRow(RowKind.FULL, cleaned_cell[0], cleaned_cell[1])
                rows.append(row)
            except IndexError:
                continue

    return title, rows

def parse(html_bytes, base_url, content_root):
    soup = BeautifulSoup(html_bytes, "html.parser")
    for selector in JUNK:
        for el in soup.select(selector):
            el.decompose()

    h1 = soup.find("h1")
    title: str = h1.get_text(strip=True) if h1 else (soup.title.string if soup.title else "?") # type: ignore

    links, seen = [], {}  # seen: path -> number, so repeats share a number
    for a in soup.find_all("a", href=True):
        path = _internal_path(a["href"], base_url, content_root)
        text = a.get_text(strip=True)
        if path is None or not text:
            continue
        if path not in seen:
            seen[path] = len(links) + 1
            links.append(Link(seen[path], text, path))
        a.append(f"[{seen[path]}]")  # marker right after the link text

    box = soup.select_one("table.infobox")
    if box is not None:
        infobox_title, infobox_rows = _parse_infobox(box)
        box.decompose()
    else:
        infobox_title, infobox_rows = None, []

    text = pypandoc.convert_text(str(soup), "plain", format="html", extra_args=["--wrap=none"])
    return Article(title, text, links, infobox_title, infobox_rows)