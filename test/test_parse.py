from wikicli import parse as parse_module
from wikicli.parse import Article, InfoRow, Link, RowKind, _internal_path, parse


def test_internal_path_accepts_internal_articles_and_decodes_paths():
    assert _internal_path(
        "A%20B#section",
        "http://wiki.test/content/book/Current",
        "http://wiki.test/content/book/",
    ) == "A B"


def test_internal_path_skips_non_article_links():
    base = "http://wiki.test/content/book/Article"
    root = "http://wiki.test/content/book/"

    assert _internal_path(None, base, root) is None
    assert _internal_path("#section", base, root) is None
    assert _internal_path("https://example.test/page", base, root) is None
    assert _internal_path("I/photo.jpg", base, root) is None
    assert _internal_path("./", base, root) is None


def test_internal_path_accepts_wikipedia_links_and_rejects_other_hosts():
    base = "https://en.wikipedia.org/wiki/Redirected_title"
    root = "https://en.wikipedia.org/wiki/"

    assert _internal_path("/wiki/Some_article#History", base, root) == "Some_article"
    assert _internal_path("https://en.wikipedia.org.evil.test/wiki/Article", base, root) is None
    assert _internal_path("https://example.test/wiki/Article", base, root) is None


def test_parse_extracts_infobox_deduplicates_links_and_removes_junk(monkeypatch):
    converted = {}

    def convert_text(html, to, format, extra_args):
        converted["html"] = html
        assert (to, format, extra_args) == ("plain", "html", ["--wrap=none"])
        return "plain article text"

    monkeypatch.setattr(parse_module.pypandoc, "convert_text", convert_text)
    html = b"""
    <html><head><title>Fallback</title><script>hidden</script></head><body>
      <h1>Example</h1>
      <table class="infobox">
        <tr><th class="infobox-above">Main<br>Subtitle</th></tr>
        <tr><th class="infobox-header">Facts</th></tr>
        <tr><th class="infobox-label">Name</th><td>A&nbsp;B<br>C<sup>1</sup></td></tr>
        <tr><td class="infobox-full-data">Extra<div>Detail</div></td></tr>
      </table>
      <p>Read <a href="/content/book/Target">Target</a> and
      <a href="/content/book/Target">again</a>.
      <a href="https://example.test/">outside</a></p>
      <div class="navbox">navigation</div>
    </body></html>
    """

    article = parse(html, "http://wiki.test/content/book/Example", "http://wiki.test/content/book/")

    assert article == Article(
        "Example",
        "plain article text",
        [Link(1, "Target", "Target")],
        [
            InfoRow(RowKind.TITLE, "Main", "Subtitle"),
            InfoRow(RowKind.HEADER, "Facts", ""),
            InfoRow(RowKind.ROW, "Name", "A B; C^1"),
            InfoRow(RowKind.FULL, "", "Extra; Detail"),
        ],
    )
    assert "[1]" in converted["html"]
    assert "hidden" not in converted["html"]
    assert "navigation" not in converted["html"]
    assert "infobox" not in converted["html"]


def test_parse_uses_document_title_when_h1_is_missing(monkeypatch):
    monkeypatch.setattr(parse_module.pypandoc, "convert_text", lambda *args, **kwargs: "")

    article = parse(b"<html><title>Fallback title</title></html>", "", "")

    assert article.title == "Fallback title"


def test_parse_resolves_wikipedia_article_links(monkeypatch):
    monkeypatch.setattr(parse_module.pypandoc, "convert_text", lambda *args, **kwargs: "")
    html = b"""
    <html><body><h1>Redirect target</h1>
      <a href="/wiki/Another_article">Another article</a>
      <a href="https://example.test/wiki/External">External</a>
    </body></html>
    """

    article = parse(
        html,
        "https://en.wikipedia.org/wiki/Redirect_target",
        "https://en.wikipedia.org/wiki/",
    )

    assert article.links == [Link(1, "Another article", "Another_article")]
