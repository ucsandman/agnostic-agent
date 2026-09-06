# Contributing

Thanks for taking the time. This page is the short version of how the repo is
laid out and what a change needs before it merges.

## Setup

```bash
git clone https://github.com/ucsandman/agnostic-agent.git
cd agnostic-agent
pip install -e ".[dev]"     # agent + pytest + ruff
```

Python 3.9+ is the only requirement. There is no Node, npm or build step.

## Run everything

```bash
ruff check .                            # lint
python -m pytest tests/ -q              # test suite
python -m agent.orchestration.docs --check   # generated orchestration docs are current
```

CI runs exactly these on Ubuntu (Python 3.9 and 3.12) and on Windows (3.12).
All three must pass on every leg.

## Where things live

| Area | Path | Notes |
|---|---|---|
| Safety policy | `agent/governance/guards.json` | The only place patterns live. Never hardcode a pattern in a guard or a UI. Shipped in the wheel via `[tool.setuptools.package-data]`; `AGNOSTIC_GUARDS_JSON` points at a different file. |
| Default system prompt | `agent/prompts/system.md` | Shipped in the wheel; the last lookup candidate. Packaged via `[tool.setuptools.package-data]`. |
| Coding agent | `agent/` | `agent/tui.py` is the default entry point, `agent/cli.py` the legacy shell. |
| Web companion | `agent/web/` | Local UI, `127.0.0.1` only. |
| Tests | `tests/` | pytest. |

## Rules for a change

- Keep the diff to the request. Do not reformat or refactor adjacent code.
- A bug fix comes with a regression test that was seen failing before the fix.
- A new slash command gets a handler in `agent/tui_commands.py` (and `agent/cli.py` if
  it should work in the legacy shell), an entry in `SLASH_COMMANDS`
  (`agent/ui_common.py`), a line in `/help`, and a row in `docs/slash-commands.md`.
- A new env var goes in `.env.example` with a comment.
- A new mutating HTTP route must be `POST` and go through the server's
  `authorized()` check.
- Anything that changes what the guard allows needs a test in
  `tests/test_guard_safety.py`.
- Update `CHANGELOG.md` under "Unreleased".

## Commit messages

Conventional commits: `feat(agent): ...`, `fix(sync): ...`, `docs: ...`,
`test: ...`, `chore: ...`.

## Platform note

The project is developed on Windows. Skill directories are linked with
`mklink /J` on Windows and symlinks elsewhere, and the scheduled jobs in `jobs/`
are PowerShell. If you hit a POSIX-only gap, a fix with a test is very welcome.
