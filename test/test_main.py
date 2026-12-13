import sys
from types import SimpleNamespace

import pytest

from wikicli import __main__ as cli
from wikicli.parse import Article, InfoRow, Link, RowKind


def _set_tty(monkeypatch, *, stdin, stdout):
    output = sys.stdout
    monkeypatch.setattr(
        cli.sys,
        "stdin",
        SimpleNamespace(isatty=lambda: stdin),
    )
    monkeypatch.setattr(
        cli.sys,
        "stdout",
        SimpleNamespace(
            isatty=lambda: stdout,
            write=output.write,
            flush=output.flush,
        ),
    )


def test_choose_accepts_number_and_unique_text_match(capsys):
    links = [Link(1, "Germany", "Germany"), Link(2, "German language", "German_language")]

    assert cli.choose("2", links) == "German_language"
    assert cli.choose("y", links) == "Germany"
    assert cli.choose("missing", links) is None
    assert capsys.readouterr().err == ""


def test_choose_lists_ambiguous_matches_and_rejects_out_of_range_number(capsys):
    links = [Link(1, "New York", "New_York"), Link(2, "New Zealand", "New_Zealand")]

    assert cli.choose("new", links) is None
    assert "1) New York" in capsys.readouterr().err
    assert cli.choose("3", links) is None


def test_pick_returns_single_hit_without_prompt(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: pytest.fail("unexpected prompt"))

    assert cli.pick([("Title", "Path")]) == "Path"


def test_pick_reports_empty_and_invalid_selection(monkeypatch):
    with pytest.raises(SystemExit, match="wiki: nothing found"):
        cli.pick([])

    monkeypatch.setattr("builtins.input", lambda prompt: "not a number")
    with pytest.raises(SystemExit, match="wiki: cancelled"):
        cli.pick([("One", "one"), ("Two", "two")])


def test_load_falls_back_to_suggestion(monkeypatch):
    calls = []
    monkeypatch.setattr(cli.client, "direct", lambda term: None)
    monkeypatch.setattr(
        cli.client,
        "suggest",
        lambda term: [("First", "First_Path"), ("Title", "Article_Path")],
    )
    monkeypatch.setattr("builtins.input", lambda prompt: "2")
    monkeypatch.setattr(cli.client, "fetch", lambda path: (b"html", path))
    monkeypatch.setattr(cli, "to_article", lambda got: calls.append(got) or "article")

    assert cli.load("query") == "article"
    assert calls == [(b"html", "Article_Path")]


def test_page_prints_without_starting_pager(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: False)
    monkeypatch.setattr(cli.subprocess, "Popen", lambda *args, **kwargs: pytest.fail("pager started"))

    cli.page("article text")

    assert capsys.readouterr().out == "article text\n"


def test_main_list_mode_prints_suggestion_titles(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["wiki", "--list", "some", "query"])
    monkeypatch.setattr(cli.client, "suggest", lambda term: [("First", "one"), ("Second", "two")])

    cli.main()

    assert capsys.readouterr().out == "First\nSecond\n"


def test_main_search_mode_browses_search_result(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["wiki", "--search", "some", "query"])
    monkeypatch.setattr(cli.client, "search_page", lambda term: (b"html", "url"))
    monkeypatch.setattr(cli, "to_article", lambda result: SimpleNamespace(text="result"))
    seen = []
    monkeypatch.setattr(cli, "browse", seen.append)

    cli.main()

    assert seen[0].text == "result"


def test_main_search_mode_prints_result_in_noninteractive_mode(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["wiki", "--search", "some", "query"])
    monkeypatch.setattr(cli.client, "search_page", lambda term: (b"html", "url"))
    monkeypatch.setattr(cli, "to_article", lambda result: SimpleNamespace(text="result"))
    _set_tty(monkeypatch, stdin=False, stdout=False)
    monkeypatch.setattr(
        "builtins.input",
        lambda *args: pytest.fail("non-interactive search prompted for input"),
    )

    cli.main()

    assert capsys.readouterr().out == "result\n"


def test_main_launches_textual_for_interactive_default_mode(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    monkeypatch.setattr(cli, "load", lambda term: "article")
    monkeypatch.setattr(
        cli.sys,
        "stdin",
        SimpleNamespace(isatty=lambda: True),
    )
    monkeypatch.setattr(
        cli.sys,
        "stdout",
        SimpleNamespace(isatty=lambda: True),
    )
    calls = []
    fetched = []
    monkeypatch.setattr(cli.client, "fetch", lambda path: fetched.append(path) or path)
    monkeypatch.setattr(cli, "to_article", lambda result: f"article:{result}")

    class FakeApp:
        def __init__(self, article, load_article):
            calls.append(("init", article, load_article))

        def run(self):
            calls.append(("run",))

    monkeypatch.setattr(cli, "WikiApp", FakeApp)
    monkeypatch.setattr(
        cli,
        "run_live",
        lambda *args: pytest.fail("Rich.Live used before Textual"),
    )

    cli.main()

    assert calls[0][:2] == ("init", "article")
    assert calls[1] == ("run",)
    assert calls[0][2]("Linked_article") == "article:Linked_article"
    assert fetched == ["Linked_article"]


def test_main_uses_plain_text_for_noninteractive_default_mode(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    article = Article(
        "Example",
        "article text",
        [],
        [
            InfoRow(RowKind.TITLE, "Infobox title", ""),
            InfoRow(RowKind.ROW, "Label", "Value"),
        ],
    )
    monkeypatch.setattr(cli, "load", lambda term: article)
    _set_tty(monkeypatch, stdin=False, stdout=False)
    monkeypatch.setattr(
        cli,
        "WikiApp",
        lambda article: pytest.fail("Textual app used in noninteractive mode"),
    )
    monkeypatch.setattr(
        cli,
        "run_live",
        lambda *args: pytest.fail("Rich.Live used in noninteractive mode"),
    )

    cli.main()

    assert capsys.readouterr().out == "Infobox title\nLabel: Value\n\narticle text\n"


def test_main_falls_back_to_rich_live_when_textual_is_unavailable(
    monkeypatch, capsys
):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    monkeypatch.setattr(cli, "load", lambda term: "article")
    _set_tty(monkeypatch, stdin=True, stdout=True)
    monkeypatch.setattr(cli, "WikiApp", None)
    calls = []
    monkeypatch.setattr(cli, "run_live", lambda *args: calls.append(args))

    cli.main()

    assert calls[0][0] == "article"
    assert "Textual is unavailable" in capsys.readouterr().err


def test_main_falls_back_on_recognized_textual_startup_failure(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    monkeypatch.setattr(cli, "load", lambda term: "article")
    _set_tty(monkeypatch, stdin=True, stdout=True)
    monkeypatch.setattr(
        cli,
        "WikiApp",
        lambda article, _load_article: SimpleNamespace(
            run=lambda: (_ for _ in ()).throw(OSError("no terminal"))
        ),
    )
    calls = []
    monkeypatch.setattr(cli, "run_live", lambda *args: calls.append(args))

    cli.main()

    assert calls[0][0] == "article"
    assert "no terminal" in capsys.readouterr().err


def test_main_falls_back_through_renderers_on_unicode_terminal_failure(
    monkeypatch, capsys
):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    article = Article("Example", "article text", [], [])
    monkeypatch.setattr(cli, "load", lambda term: article)
    _set_tty(monkeypatch, stdin=True, stdout=True)
    monkeypatch.setattr(
        cli,
        "WikiApp",
        lambda article, _load_article: SimpleNamespace(
            run=lambda: (_ for _ in ()).throw(UnicodeError("textual encoding"))
        ),
    )
    monkeypatch.setattr(
        cli,
        "run_live",
        lambda *args: (_ for _ in ()).throw(
            cli.LiveTerminalError("live encoding")
        ),
    )
    monkeypatch.setattr("builtins.input", lambda prompt: "")

    cli.main()

    output = capsys.readouterr()
    assert output.out == "article text\n"
    assert "Textual could not start (textual encoding)" in output.err
    assert "Rich.Live could not render (live encoding)" in output.err


def test_main_propagates_unexpected_textual_startup_failure(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    monkeypatch.setattr(cli, "load", lambda term: "article")
    _set_tty(monkeypatch, stdin=True, stdout=True)
    monkeypatch.setattr(
        cli,
        "WikiApp",
        lambda article, _load_article: SimpleNamespace(
            run=lambda: (_ for _ in ()).throw(ValueError("application bug"))
        ),
    )

    with pytest.raises(ValueError, match="application bug"):
        cli.main()


def test_main_degrades_to_plain_text_after_rich_live_failure(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    article = Article("Example", "article text", [], [])
    monkeypatch.setattr(cli, "load", lambda term: article)
    _set_tty(monkeypatch, stdin=True, stdout=True)
    monkeypatch.setattr(cli, "WikiApp", None)
    monkeypatch.setattr(
        cli,
        "run_live",
        lambda *args: (_ for _ in ()).throw(
            cli.LiveTerminalError("render failure")
        ),
    )
    inputs = iter([""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))

    cli.main()

    output = capsys.readouterr()
    assert output.out == "article text\n"
    assert "render failure" in output.err


def test_plain_fallback_supports_link_follow_and_back(monkeypatch, capsys):
    first = Article("First", "first text", [Link(1, "Second", "second")], [])
    second = Article("Second", "second text", [], [])
    monkeypatch.setattr(cli.client, "fetch", lambda path: path)
    monkeypatch.setattr(cli, "to_article", lambda result: second)
    answers = iter(["1", "b", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))

    cli.browse_plain(first)

    output = capsys.readouterr().out
    assert output.count("first text") == 2
    assert output.count("second text") == 1


def test_main_propagates_unexpected_rich_live_failure(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["wiki", "Example"])
    monkeypatch.setattr(cli, "load", lambda term: "article")
    _set_tty(monkeypatch, stdin=True, stdout=True)
    monkeypatch.setattr(cli, "WikiApp", None)
    monkeypatch.setattr(
        cli,
        "run_live",
        lambda *args: (_ for _ in ()).throw(ValueError("renderer bug")),
    )

    with pytest.raises(ValueError, match="renderer bug"):
        cli.main()
