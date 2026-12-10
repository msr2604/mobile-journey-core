"""The hook that keeps blocked sites out of research's web tools (llm/search_guard.py)."""

import io
import json
from typing import Any

import pytest

from journey_core.llm import search_guard
from journey_core.llm.search_guard import BLOCK, decide, host_of, main, names_site

BLOCKED = ["github.com", "play.google.com"]


def fetch(url: str) -> dict[str, Any] | None:
    return decide({"tool_name": "WebFetch", "tool_input": {"url": url}}, BLOCKED)


def search(**tool_input: Any) -> dict[str, Any] | None:
    return decide({"tool_name": "WebSearch", "tool_input": {"query": "q", **tool_input}},
                  BLOCKED)


def decision(answer: dict[str, Any] | None) -> str:
    assert answer is not None
    return str(answer["hookSpecificOutput"]["permissionDecision"])


@pytest.mark.parametrize("url", [
    "https://github.com/owner/repo",
    "https://gist.github.com/x",                                   # a subdomain
    "https://web.archive.org/web/2026/https://github.com/owner/repo",
    "https://r.jina.ai/https://github.com/owner/repo",
    "https://translate.google.com/translate?u=https://github.com/owner/repo",
    "https://translate.google.com/translate?sl=auto&u=https%3A%2F%2Fgithub.com%2Fx",
    "https://proxy.example/view#url=github.com/owner/repo",
    "https://github-com.translate.goog/owner/repo?_x_tr_sl=auto",
    "https://play-google-com.translate.goog/store/apps/details?id=x",
    "not an address at all ://",
])
def test_a_blocked_page_or_a_copy_of_one_is_refused(url: str) -> None:
    assert decision(fetch(url)) == "deny"


@pytest.mark.parametrize("url", [
    "https://en.wikipedia.org/wiki/GitHub",
    "https://example.com/blog?ref=github.com",                     # a mention, not a copy
    "https://example.com/news/github.com-is-down",
    "https://example.com/translate?u=https://en.wikipedia.org/wiki/X",
    "https://notgithub.com/x",
    "https://other-site.translate.goog/x",
])
def test_other_pages_go_through_unchanged(url: str) -> None:
    assert fetch(url) is None


def test_names_site_reads_the_path_query_and_fragment() -> None:
    assert names_site("https://a.example/x/github.com/y", "github.com")
    assert names_site("https://a.example/?u=https://github.com/y", "github.com")
    assert names_site("https://a.example/#https://github.com/y", "github.com")
    assert not names_site("https://a.example/?ref=github.com", "github.com")
    assert not names_site("https://a.example/?u=https://github.community/y", "github.com")


def test_host_of_is_the_bare_lowercase_host() -> None:
    assert host_of("https://Docs.GitHub.com/x") == "docs.github.com"
    assert host_of("*.github.com") == "github.com"
    assert host_of("github.com.") == "github.com"
    assert host_of("") == ""


def test_a_search_gets_the_blocked_sites_added() -> None:
    answer = search(blocked_domains=["example.org"])
    assert decision(answer) == "allow"
    assert answer is not None
    updated = answer["hookSpecificOutput"]["updatedInput"]
    assert updated["blocked_domains"] == ["github.com", "play.google.com", "example.org"]
    assert "allowed_domains" not in updated


def test_a_search_limited_to_some_sites_keeps_only_the_clear_ones() -> None:
    answer = search(allowed_domains=["en.wikipedia.org", "github.com", "google.com"])
    assert answer is not None
    updated = answer["hookSpecificOutput"]["updatedInput"]
    # google.com is a parent of a blocked site, so it would let that site through
    assert updated["allowed_domains"] == ["en.wikipedia.org"]
    assert "blocked_domains" not in updated


def test_a_search_limited_to_blocked_sites_only_is_refused() -> None:
    assert decision(search(allowed_domains=["github.com", "gist.github.com"])) == "deny"


def test_other_tools_are_left_alone() -> None:
    assert decide({"tool_name": "Read", "tool_input": {"file_path": "/x"}}, BLOCKED) is None


def run(argv: list[str], stdin: str, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    monkeypatch.setattr(search_guard.sys, "stdin", io.StringIO(stdin))
    code = main(argv)
    return code, capsys.readouterr().out


def test_main_writes_its_decision_as_json(monkeypatch: pytest.MonkeyPatch,
                                          capsys: pytest.CaptureFixture[str]) -> None:
    event = {"tool_name": "WebFetch", "tool_input": {"url": "https://github.com/x"}}
    code, out = run(["github.com"], json.dumps(event), monkeypatch, capsys)
    assert code == 0
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_main_says_nothing_for_a_page_it_lets_through(
        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    event = {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com/"}}
    assert run(["github.com"], json.dumps(event), monkeypatch, capsys) == (0, "")


@pytest.mark.parametrize(("argv", "stdin"), [
    ([], json.dumps({"tool_name": "WebFetch", "tool_input": {"url": "https://x.org"}})),
    (["github.com"], "not json"),
    (["github.com"], "[1, 2]"),
    (["github.com"], json.dumps({"tool_name": "WebFetch", "tool_input": "x"})),
])
def test_anything_it_cannot_read_refuses_the_call(
        argv: list[str], stdin: str, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    assert run(argv, stdin, monkeypatch, capsys) == (BLOCK, "")


def test_research_does_not_fetch_addresses_that_are_not_public() -> None:
    for url in ("http://127.0.0.1:8080/x", "http://192.168.1.5/", "http://169.254.169.254/x",
                "http://2130706433/", "http://[::1]/", "http://localhost/",
                "http://printer.local/", "http://intranet/wiki"):
        answer = search_guard.decide({"tool_name": "WebFetch", "tool_input": {"url": url}}, [])
        assert answer is not None, url
        assert "not a public address" in str(answer), url
    for url in ("https://en.wikipedia.org/wiki/Bus", "https://8.8.8.8/"):
        event = {"tool_name": "WebFetch", "tool_input": {"url": url}}
        assert search_guard.decide(event, []) is None
