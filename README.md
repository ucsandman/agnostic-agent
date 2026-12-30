# agnostic-agent

**A standalone Python coding agent.** Looking for the rules and hooks you install in an existing coding CLI? See [Agnostic-AI](https://github.com/ucsandman/Agnostic-AI).

[![CI](https://github.com/ucsandman/agnostic-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ucsandman/agnostic-agent/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

A model-agnostic terminal coding agent. It runs against a local model, a hosted
API or a subscription CLI you are already logged into, and it runs against all
of them under the same safety policy.

- **Agent.** `agnostic` is a Textual TUI coding agent with file / shell / search
  tools, subagents, an AST symbol index, checkpoints, a test-and-fix loop and an
  arrow-key `/model` picker covering LM Studio and Ollama, hosted Gemini /
  Claude / GPT / DeepSeek presets, and logged-in `claude` / `codex` / `agy` CLIs
  with no API key (with per-subscription model pinning and session continuity).
  It has persistent auto-memory, MCP tool servers (`.mcp.json`), per-model
  cost/latency tracking, a multi-line composer, double-Esc rewind, a `/diff`
  turn browser, `!cmd` shell escape and a headless `agnostic -p` mode for
  scripting it as a subagent.
- **Orchestration.** Adaptive orchestration adds bounded recursive delegation,
  direct cross-level delegation, parallel specialists, and focused
  stronger-model advisors through the same provider abstraction.
- **Policy.** `agent/governance/guards.json` is read by the Python guard and
  ships inside the package, so an installed wheel has the same policy. Secret
  paths are always blocked; hard-stop commands need a human unless you opt in; a
  missing or unreachable policy fails closed.

Developed on Windows 11; CI runs on Ubuntu with Python 3.9 and 3.12 and on
Windows with 3.12.

**Related:** [Agnostic-AI](https://github.com/ucsandman/Agnostic-AI) is the
harness — one working agreement, ported to every AI coding client. This agent
runs standalone, and picks up the harness's compiled rules and shared Node
guards when you point `AGNOSTIC_HARNESS_ROOT` at a checkout of it.

## Quick start

Requirements: Python 3.9+. Nothing else.

```bash
git clone https://github.com/ucsandman/agnostic-agent.git
cd agnostic-agent
pip install -e .

# Start the coding agent (auto-picks your last /model choice, else the best
# installed subscription CLI, else an API-key preset, else local LM Studio)
agnostic
agnostic --url http://localhost:11434/v1 --model qwen2.5-coder   # Ollama
agnostic -p "explain #CodebaseIndexer in @agent/tools/indexer.py"  # one shot
```

The agent starts with a working agreement built in
(`agent/prompts/system.md`). To run it on your own rules instead, point
`AGNOSTIC_SYSTEM_PROMPT` at a markdown file, or drop one at
`~/.agnostic/system_prompt.md`. Either way the workspace's own `AGENTS.md` /
`CLAUDE.md` is appended and wins. See
[docs/configuration.md](docs/configuration.md).

## The agent in two minutes

```
agnostic > /model                      # pick endpoint, preset and effort
agnostic > @agent/loop.py how does tool dispatch work?
agnostic > /plan add a --dry-run flag to the indexer
agnostic > /test                       # detect runner, loop fixes until green
agnostic > /review                     # reviewer subagent over the diff
agnostic > /org on                     # enable adaptive hierarchy + advisors
agnostic > /org tree                   # inspect delegation and advisor edges
agnostic > /commit
```

- `@path` injects a file, `#symbol` injects one function or class from the
  AST index. Tab completes both against the workspace index, in either shell.
- Read-only tools (`read_file`, `grep_search`, `find_files`, `get_outline`,
  `find_symbol`) run in parallel when the model asks for several at once.
  `read_file` and `get_outline` truncate past 120 lines to head and tail (an
  explicit line range is never truncated); `grep_search` and `find_files` stop
  at 40 and 50 results and say so.
- `/trust reads|tests|all` sets the session tier. Only `all` lets hard-stop
  commands run without a prompt; start with `--ask-permissions` to be asked
  instead of denied. Secret paths are blocked in every tier.
- `/undo`, `/checkpoint`, `/session`, `/compact`, `/swarm`, `/diagram`,
  `/pr`, `/learn` and the rest are in
  [docs/slash-commands.md](docs/slash-commands.md).
- `/org` enables and inspects adaptive orchestration. Roles are capability
  profiles, not hard-coded model ranks; see
  [docs/orchestration.md](docs/orchestration.md) for hierarchy, advisor,
  mixed-provider, permission, cancellation, and workspace behavior.
- `agnostic --web` (or `/web`) starts a browser companion on 7843 (next free
  port if taken) with live telemetry, diffs and a context meter. It binds
  `127.0.0.1`, and its mutating routes need a per-process token and a loopback
  origin.
- Prefer a classic readline shell? `agnostic-legacy` runs the same loop with
  prompt_toolkit.

## Documentation

| | |
|---|---|
| [docs/configuration.md](docs/configuration.md) | Every env var, CLI flags, the system prompt lookup, trust tiers, headless mode, uninstall. |
| [docs/slash-commands.md](docs/slash-commands.md) | Every slash command, and whether the TUI or legacy shell handles it. |
| [docs/orchestration.md](docs/orchestration.md) | Adaptive role graph, hierarchy/advisor/swarm semantics, limits, mixed-provider configuration, and lifecycle. |
| [docs/subscriptions.md](docs/subscriptions.md) | Running on a logged-in `claude` / `codex` / `agy` CLI with no API key. |
| [docs/mcp.md](docs/mcp.md) | MCP tool servers via `.mcp.json`. |
| [docs/memory.md](docs/memory.md) | What the agent remembers between sessions, and where. |
| [docs/usage.md](docs/usage.md) | Per-model cost and latency tracking. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Setup, test commands, where things live, rules for a change. |
| [SECURITY.md](SECURITY.md) | Scope, reporting, what the guard is not. |
| [CHANGELOG.md](CHANGELOG.md) | Release notes. |

## Repository layout

```
agent/          tui.py (default entry point), cli.py (legacy shell), loop.py,
                headless.py, prompts/ (bundled default system prompt),
                llm/ (client, presets, endpoint detector), tools/ (registry, indexer,
                subagents, MCP), orchestration/ (roles, routing, graph, execution,
                workspaces), governance/ (guard, audit, undo, context, sessions,
                memory, guards.json — the safety policy, packaged with the agent),
                workflows/ (swarm, tester, pr_pilot, diagram, scheduler), web/
docs/           Configuration, slash commands, orchestration, MCP, memory, usage
tests/          pytest suite
```

## Development

```bash
pip install -e ".[dev]"
ruff check .
python -m pytest tests/ -q
python -m agent.orchestration.docs --check
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
