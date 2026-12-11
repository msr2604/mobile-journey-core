# 🤖 Two ways to call the model

One `Request` in, one `Reply` out. The answer must match a JSON schema.

| | `plan` (default) | `api` |
|---|---|---|
| How | runs `claude -p` on your machine | calls the Anthropic Messages API |
| You need | `claude`, signed in to a Claude plan | `pip install "mobile-journey-core[api]"`, `ANTHROPIC_API_KEY` |
| Who pays | your Claude plan | the key's account, per call, with no limit set here |
| Tried for real | yes | not yet: tested only against a stand-in for the API |

Pick one with a tool's `--backend` flag, else `JOURNEY_BACKEND`, else `plan`. The plan
backend refuses a `claude` signed in with an API key, since that would bill the API.

## 📦 How a plan call is boxed in

| Limit | How |
|---|---|
| none of your Claude Code settings, hooks, MCP servers, CLAUDE.md or memory | `--setting-sources ""`, `--strict-mcp-config`, env switches |
| no keys or tokens | variables named like a key, token, secret or password are dropped |
| no tools, or only web search and fetch | `--tools ""`, or `WebSearch,WebFetch` for research |
| blocked sites stay out | fetch rules, plus the `search_guard.py` hook |
| a time limit | 600 s a call, 1500 s for research |

A call may read the web or look at screenshots, never both.

## 🚧 The search guard

Claude Code runs this hook before each web search and page fetch. Real runs:

```text
$ echo '{"tool_name":"WebSearch","tool_input":{"query":"wikipedia app features"}}' \
    | python -I search_guard.py github.com
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "permissionDecisionReason": "blocked sites left out of the search", "updatedInput": {"query": "wikipedia app features", "blocked_domains": ["github.com"]}}}

$ echo 'nonsense' | python -I search_guard.py github.com; echo "exit $?"
journey search guard: Expecting value: line 1 column 1 (char 0)
exit 2
```

Exit code 2 makes Claude Code refuse the call, so a broken hook lets nothing through. That
needs Claude Code 2.1.295 or later; a research call refuses to run on an older one. The hook
also refuses copies of blocked pages (archives, translators) and private addresses.

## ⚠️ What the api backend lacks

- None of the box above. The key stays in the tool's environment.
- Search and fetch run on Anthropic's servers, where the hook cannot run. Instead a fixed
  list of archive, translation and reader sites is blocked. A copy site not on it gets through.
- A call already sent cannot be taken back. It is billed.
