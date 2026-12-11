"""Article HTML -> plain text with numbered internal links."""
import unicodedata
from dataclasses import dataclass, field
from enum import Enum, auto
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

import pypandoc
from bs4 import BeautifulSoup, Tag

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
    ".geo-multi-punct", 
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
    path: str  # article path, relative to the backend's article root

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
    infobox: list[InfoRow] = field(default_factory=list)


def _internal_path(href, base_url, content_root):
    """Article path for an internal link, or None to skip it."""
    if not href or href.startswith("#") or not content_root:
        return None
    full, _ = urldefrag(urljoin(base_url, href))
    root = urlsplit(content_root)
    target = urlsplit(full)
    if (
        target.scheme != root.scheme
        or target.netloc != root.netloc
        or not target.path.startswith(root.path)
    ):
        return None  # external site
    path = unquote(target.path[len(root.path):])
    if not path or path.startswith("I/"):  # skip images
        return None
    return path

def _clean_cell(cell: Tag) -> list[str]:
    for br in cell.find_all("br"):
        br.replace_with("\n")
    for el in cell.find_all(["li", "div"]):
        el.insert(0, "\n")
        el.append("\n")
    for sup in cell.find_all("sup"):
        sup.replace_with("^" + sup.get_text())
    text = cell.get_text().translate(_CLEAN)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    lines = [line.strip() for line in text.split("\n")]
    return [line for line in lines if line]

def _parse_infobox(box) -> list[InfoRow]:
    rows = []
    for tr in box.find_all("tr"):
        th = tr.find("th")
        td = tr.find("td")
        th_lines = _clean_cell(th) if th else []
        td_lines = _clean_cell(td) if td else []
        classes = (th.get("class") or []) if th else []
        if not th_lines and not td_lines:
            continue
        if "infobox-above" in classes:
            title = th_lines[0] if th_lines else ""
            subtitle = " / ".join(th_lines[1:])
            row = InfoRow(RowKind.TITLE,title, subtitle)
            rows.append(row)
        elif "infobox-header" in classes:
            row = InfoRow(RowKind.HEADER, " ".join(th_lines[0:]), "")
            rows.append(row)
        elif "infobox-label" in classes and td_lines:
            row = InfoRow(RowKind.ROW, " ".join(th_lines[0:]), "; ".join(td_lines[0:]))
            rows.append(row)
        elif td_lines and "infobox-full-data" in (td.get("class") or []):
            row = InfoRow(RowKind.FULL, "", "; ".join(td_lines))
            rows.append(row)
    return rows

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
        infobox_rows = _parse_infobox(box)
        box.decompose()
    else:
        infobox_rows = []

    text = pypandoc.convert_text(str(soup), "plain", format="html", extra_args=["--wrap=none"])
    return Article(title, text, links, infobox_rows)