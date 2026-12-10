import sys
from types import SimpleNamespace

import pytest

from wikicli import __main__ as cli
from wikicli.parse import Link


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
    monkeypatch.setattr(cli.client, "suggest", lambda term: [("Title", "Article_Path")])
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

    class FakeApp:
        def __init__(self, article):
            calls.append(("init", article))

        def run(self):
            calls.append(("run",))

    monkeypatch.setattr(cli, "WikiApp", FakeApp)
    monkeypatch.setattr(
        cli,
        "WikiLayout",
        lambda article: pytest.fail("Rich layout used in interactive mode"),
    )

    cli.main()

    assert calls == [("init", "article"), ("run",)]


def test_main_keeps_rich_fallback_for_noninteractive_default_mode(monkeypatch):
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
        SimpleNamespace(isatty=lambda: False),
    )
    layouts = []
    printed = []
    monkeypatch.setattr(
        cli,
        "WikiLayout",
        lambda article: layouts.append(article) or SimpleNamespace(layout="rich layout"),
    )
    monkeypatch.setattr(cli, "rprint", printed.append)
    monkeypatch.setattr(
        cli,
        "WikiApp",
        lambda article: pytest.fail("Textual app used in noninteractive mode"),
    )

    cli.main()

    assert layouts == ["article"]
    assert printed == ["rich layout"]
