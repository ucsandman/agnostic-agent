# Configuration

## Files you edit

| File | Purpose |
|---|---|
| `agent/governance/guards.json` | Secret paths, blocked commands, hard-stop patterns, DashClaw thresholds (the DashClaw section only matters to an external harness's Node hooks; this repo's own guard never reads it). Read by `agent/governance/guard.py` and shipped inside the package; override the path with `AGNOSTIC_GUARDS_JSON`. |
| `.agnostic/orchestration.json` | Optional project role graph, models, permissions, workspaces, limits, and routing preferences. |

## Environment variables

Nothing loads `.env` for you; export variables in your shell or CI.
`.env.example` lists every variable with a comment. Summary:

| Variable | Used by | Default |
|---|---|---|
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` (or `GOOGLE_API_KEY`), `DEEPSEEK_API_KEY` | hosted presets in `/model` (`agent/llm/client.py`) | unset (preset refuses to start) |
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | generic OpenAI-compatible preset | `http://localhost:1234/v1`, `local-model`, `lm-studio` |
| `AGNOSTIC_SPINNER_VERBS` | TUI busy-spinner verb pool override, comma separated (`agent/ui_common.py`) | unset; falls back to the built-in verb pool |
| `AGNOSTIC_GUARDS_JSON` | `agent/governance/guard.py` | unset; the guard then tries `$AGNOSTIC_HARNESS_ROOT/core/safety/guards.json`, then a `core/safety/guards.json` above its own file, then the packaged `agent/governance/guards.json` |
| `AGNOSTIC_SYSTEM_PROMPT` | system prompt lookup (`agent/loop.py`) | unset; falls through to the next lookup step — see [System prompt](#system-prompt) |
| `AGNOSTIC_HARNESS_ROOT` | system prompt lookup and lifecycle hooks (`agent/loop.py`, `agent/governance/interceptor.py`) | unset; standalone — bundled prompt only, no Node guard hooks |
| `AGNOSTIC_STUCK_REMIND_AT` | stuck detection (`agent/governance/stuck.py`): the identical-call streak length that gets a one-time reminder on the tool result | `5`; `0` disables the reminder |
| `AGNOSTIC_STUCK_STOP_AT` | stuck detection: the identical FAILING streak length that ends the turn instead of running to the step cap. Successful repeats never terminate | `8`; `0` disables termination |

The agent's web companion (`agnostic --web`, `/web`) starts on 7843. Every
server here walks up to the next free port when its default is already taken by
another local app, and prints the URL it actually bound.

## Agent command-line flags

```
agnostic [--url URL] [--model NAME] [--api-key KEY] [--full-prompt]
         [--prompt TEXT | -p TEXT | --print TEXT] [--output-format text|json]
         [--yes] [--ask-permissions] [--web] [--version]
agnostic-legacy   (same flags, prompt_toolkit shell)
```

| Flag | Effect |
|---|---|
| `--url` | OpenAI-compatible base URL (LM Studio `http://localhost:1234/v1`, Ollama `http://localhost:11434/v1`, ...). |
| `--model` | Model id. `/doctor` can detect it from the endpoint. |

With `--url` and `--model` untouched, startup does **not** assume a local
endpoint: it picks the last `/model` choice (persisted in
`~/.agnostic/settings.json`), else the best installed subscription CLI
(`claude`, then `codex`, then `agy`), else the first API-key preset whose env
var is set, and only then falls back to the local endpoint.

| `--api-key` | Key for `--url`; defaults to `lm-studio`. |
| `--full-prompt` | Send the whole prompt file found by the [system prompt](#system-prompt) lookup. Without it the agent runs on the same rules clipped to ~4 KB for small local context windows — never on a summary. |
| `-p`, `--prompt`, `--print` | Run one prompt headlessly and exit — see [Headless / scripting](#headless--scripting). `-` reads the prompt from stdin. |
| `--output-format` | `text` (default) or `json`, for `-p` runs. |
| `-y`, `--yes` | `-p` only: approve hard stops instead of denying them. |
| `--ask-permissions` | Prompt y/n on hard-stop commands. **Without it hard stops are denied**, never auto-approved. |
| `--web` | Start the companion UI on 7843 (next free port if taken). |
| `--legacy` | (`agnostic` only) Run the prompt_toolkit shell instead of the TUI; same as `agnostic-legacy`. |
| `--version` | Print the version and exit. |

Presets, effort levels and subscription bridges are chosen at runtime with
`/model`; see [`slash-commands.md`](slash-commands.md).

## Adaptive orchestration

Orchestration is off when `.agnostic/orchestration.json` is absent. Enable it
for the current interactive session with `/org on`, or set `"enabled": true`
in the project file so TUI, legacy, and headless runs start consistently. The
optional config supports base roles, preset/provider/model/effort selection,
visible fallback targets, child and advisor allowlists, tool permissions,
workspace mode, graph/model-call limits, and routing thresholds.

Role model settings reuse `LLMConfig.PRESETS` and subscription bridges. They do
not load keys or implement provider clients independently (a provider without a
preset takes `base_url` and, optionally, `api_key_env`). Subagents run on
subscriptions or local models only (`allow_api_models` opts a project into metered
providers), and an expensive interactive model (Fable) forces delegate-first
orchestration. Graph limits reset at the start of each turn and each `/research`,
`/review`, or `/swarm`. Invalid JSON,
unknown roles, delegation cycles, or unsafe limits disable orchestration with a
visible error; flat `invoke_subagent`, `/research`, `/review`, and `/swarm`
remain usable. See [adaptive orchestration](orchestration.md) for the complete
schema and mixed-provider example.

## Headless / scripting

`-p` (aliases `--prompt`, `--print`) runs exactly one turn with no TUI:

- **stdout** — the final assistant text and nothing else (or one JSON object with
  `--output-format json`), so it pipes.
- **stderr** — every tool, system and error line, prefixed `[tool_start]`, `[error]`, ...
- **exit code** — `0` on a clean turn, `1` if the turn emitted an error (including the
  max-steps cap), `2` for an empty prompt.
- Hard-stop confirmations are **denied** unless you pass `--yes`; `--ask-permissions`
  does nothing here because there is no terminal to answer on.
- `--model <preset key>` switches preset (e.g. `--model sub-claude-code`); any other
  value is a model id. `--web` still starts the companion, but never opens a browser.

```bash
agnostic -p 'summarise README.md' 2>/dev/null          # answer only
git diff | agnostic -p - --output-format json          # prompt from stdin
agnostic -p 'how many python files?' --output-format json | jq -r .result
```

The JSON object:

```json
{
  "result": "37",
  "tool_calls": [{"name": "run_command", "preview": "run_command({\"command\": \"...\"})"}],
  "usage": {"prompt_tokens": 5123, "completion_tokens": 88, "cost_usd": 0.02, "calls": 2},
  "model": "claude-opus-5",
  "ok": true,
  "orchestration": {"nodes": [{"relationship": "root"}], "edges": []}
}
```

`usage` is `null` when the run recorded nothing in `.agnostic/usage.jsonl`, and
`cost_usd` is `null` when any call in the run had no price (see [`usage.md`](usage.md)).

## System prompt

The agent looks for its system prompt in this order, using the first one found:

1. `AGNOSTIC_SYSTEM_PROMPT` — an absolute path to a markdown file, if set and readable.
2. `$AGNOSTIC_HARNESS_ROOT/storage/compiled/system_prompt.md` — the compiled rules
   from an Agnostic-AI harness checkout, if `AGNOSTIC_HARNESS_ROOT` is set.
3. `~/.agnostic/system_prompt.md`.
4. The bundled default shipped with the package at `agent/prompts/system.md`.

Without `--full-prompt` the base prompt found above is clipped to ~4 KB for
small local context windows — it is always the real prompt, clipped, never a
hand-written summary.

Appended to it, if present in the workspace: the first of `AGENTS.md`,
`CLAUDE.md`, `GEMINI.md`, `CONVENTIONS.md`, plus `.agnostic/state.md`, clipped to
~6 KB under a `### [Project Agreement: <file>]` heading, and it overrides the
base prompt. Without `--full-prompt` the project agreement is dropped when it
would push the prompt past ~8 KB.

Pointing `AGNOSTIC_HARNESS_ROOT` at an [Agnostic-AI](https://github.com/ucsandman/Agnostic-AI)
checkout also wires in the harness's shared Node guard hooks (`$AGNOSTIC_HARNESS_ROOT/engine/hooks`)
alongside its compiled system prompt. Both are optional: with `AGNOSTIC_HARNESS_ROOT`
unset the agent runs standalone on the in-process Python `SafetyGuard` and the
bundled prompt, and using the Node hooks requires Node to be installed.

## Trust tiers

`/trust reads|tests|all` sets the session tier (`strict`, `trust-reads`
(default), `trust-tests`, `trust-all`); `/untrust` returns to `strict`. What the
tier changes today (`agent/governance/guard.py → check_command_safety`):

| Tier | Hard-stop commands (force push, deploys, destructive git/db ops, ...) |
|---|---|
| `strict`, `trust-reads`, `trust-tests` | Require a human. Prompted if the agent was started with `--ask-permissions`, otherwise **denied**. |
| `trust-all` | Run without confirmation. |

Commands and file paths matching the secret patterns in `guards.json` (or the
file named by `AGNOSTIC_GUARDS_JSON`, if set) are blocked in every tier, with no
override. Every hard-stop decision is written to the session audit (`/audit`).

## Uninstall

1. `pip uninstall agnostic-agent`.
2. Delete `~/.agnostic/` — home-level state: the last `/model` choice
   (`settings.json`) and, if you placed one there for step 3 of the
   [system prompt](#system-prompt) lookup, `system_prompt.md`.
3. Delete the workspace's `.agnostic/` directory — project-level state:
   `orchestration.json`, `state.md`, `usage.jsonl`, `mcp.json`, and session data.
