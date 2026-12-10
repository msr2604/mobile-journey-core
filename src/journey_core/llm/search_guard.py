"""A Claude Code PreToolUse hook that keeps blocked sites out of research's web tools.

Claude Code's permission rules can refuse a page fetch by site, but not a web search. This
hook runs before every WebSearch and WebFetch of a research call (`claude_code.py` installs
it through `--settings`) and gets the blocked sites as its arguments:

- WebSearch: the blocked sites are added to the search's own `blocked_domains`, so the
  search service leaves their pages out and the model never sees them. A search the model
  limited to some sites (`allowed_domains`) keeps only the sites that are not blocked (the
  two lists cannot be sent together); if none is left, the search is refused.
- WebFetch: a page on a blocked site is refused (the permission rules already do this; the
  hook is a second lock), and so is a copy of one, which the permission rules cannot see:
  an address that names a blocked site in its path (`web.archive.org/web/2026/https://
  github.com/...`, a reader proxy), passes a page there in its query or fragment
  (`translate.google.com/translate?u=https://github.com/...`), or is a translation host's
  copy of the site (`github-com.translate.goog`).

It reads the hook's JSON on stdin and writes its decision as JSON on stdout. Anything it
cannot read ends in exit code 2, which refuses the tool call: a broken hook never lets a
search through unfiltered. Standard library only, so it runs with `python -I`.
"""

import ipaddress
import json
import re
import sys
from typing import Any
from urllib.parse import unquote, urlsplit

BLOCK = 2           # the exit code that makes Claude Code refuse the tool call


def host_of(text: str) -> str:
    """The bare host of a site or address: "https://Docs.GitHub.com/x" -> "docs.github.com"."""
    text = text.strip().lower()
    if "://" not in text:
        text = "//" + text
    host = urlsplit(text).hostname or ""
    return host.removeprefix("*.").strip(".")


def on_site(host: str, site: str) -> bool:
    """The host is the site or one of its subdomains."""
    return host == site or host.endswith("." + site)


def names_site(url: str, site: str) -> bool:
    """The address is a copy of a page on `site`: it names the site in its path, as a
    whole name, or passes an address there in its query or fragment (`?u=https://github.com
    /x`, `#url=github.com/x`). A bare mention in the query (`?ref=github.com`) is no copy."""
    text = url.strip()
    parts = urlsplit(text if "://" in text else "//" + text)
    if _mentions(unquote(unquote(parts.path)), site):
        return True
    for value in _values(parts.query) + _values(parts.fragment):
        if ("://" in value or "/" in value) and _mentions(value, site):
            return True
    return False


def _mentions(text: str, site: str) -> bool:
    return bool(re.search(rf"(?<![\w-]){re.escape(site)}(?![\w-]|\.\w)", text.lower()))


def _values(part: str) -> list[str]:
    """Each value in a query or fragment, decoded twice (an address inside an address)."""
    out = []
    for pair in part.split("&"):
        value = pair.partition("=")[2] if "=" in pair else pair
        out.append(unquote(unquote(value.replace("+", " "))))
    return out


def translated_copy(host: str, site: str) -> bool:
    """`github-com.translate.goog`: Google's translated copy of a site, whose name has
    every "-" doubled and every "." turned into "-"."""
    if not host.endswith(".translate.goog"):
        return False
    return host.removesuffix(".translate.goog").split(".")[-1] == (
        site.replace("-", "--").replace(".", "-"))


_LOCAL_NAMES = ("localhost", "local", "localdomain", "internal", "intranet", "lan", "home",
                "corp", "test", "invalid", "example")


def private_host(host: str) -> bool:
    """A host that is not on the public internet, told from how it is written: an address
    in a private, loopback, link-local or reserved range (also written as one number), or
    a name that ends in a local-only word ("printer.local", "localhost"). A public name
    that resolves to a private address is not caught here: nothing is looked up."""
    host = host.strip("[]").lower()
    try:
        address = ipaddress.ip_address(int(host, 0) if re.fullmatch(r"0x[0-9a-f]+|\d+", host)
                                       else host)
    except ValueError:
        return "." not in host or host.rsplit(".", 1)[-1] in _LOCAL_NAMES
    return not address.is_global


def overlaps(a: str, b: str) -> bool:
    return on_site(a, b) or on_site(b, a)


def decide(event: dict[str, Any], blocked: list[str]) -> dict[str, Any] | None:
    """The hook's answer for one tool call, or None to let it go on unchanged."""
    tool = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        raise ValueError("no tool_input")
    if tool == "WebSearch":
        return search(tool_input, blocked)
    if tool == "WebFetch":
        url = str(tool_input.get("url") or "")
        host = host_of(url)
        if not host or any(on_site(host, site) or names_site(url, site)
                           or translated_copy(host, site) for site in blocked):
            return deny(f"{host or 'this address'} is a blocked site: research does not "
                        "read source code or app downloads")
        if private_host(host):
            return deny(f"{host} is not a public address: research reads the public web "
                        "only")
        return None
    return None


def search(tool_input: dict[str, Any], blocked: list[str]) -> dict[str, Any]:
    updated = dict(tool_input)
    allowed = [host_of(str(d)) for d in tool_input.get("allowed_domains") or []]
    allowed = [d for d in allowed if d]
    if allowed:
        # a search limited to some sites: keep those that are clear of every blocked site
        # (a parent such as "googleusercontent.com" would let a blocked subdomain through)
        kept = [d for d in allowed if not any(overlaps(d, site) for site in blocked)]
        if not kept:
            return deny("every site this search was limited to is blocked: research does "
                        "not read source code or app downloads")
        updated["allowed_domains"] = kept
        updated.pop("blocked_domains", None)
    else:
        own = [host_of(str(d)) for d in tool_input.get("blocked_domains") or []]
        updated.pop("allowed_domains", None)
        updated["blocked_domains"] = list(dict.fromkeys([*blocked, *(d for d in own if d)]))
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "allow",
        "permissionDecisionReason": "blocked sites left out of the search",
        "updatedInput": updated}}


def deny(why: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": why}}


def main(argv: list[str]) -> int:
    try:
        blocked = [h for h in (host_of(a) for a in argv) if h]
        if not blocked:
            raise ValueError("no blocked sites given")
        event = json.loads(sys.stdin.read())
        if not isinstance(event, dict):
            raise ValueError("the hook input is not a JSON object")
        answer = decide(event, blocked)
    except Exception as err:            # anything unreadable refuses the call
        print(f"journey search guard: {err}", file=sys.stderr)
        return BLOCK
    if answer is not None:
        print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
