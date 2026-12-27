# Agent Skills

Agent skills for AI coding agents, following the [Agent Skills](https://agentskills.io) open standard.

## Installation

The skills reach the team's machines through the
[evo-agents hub](https://github.com/maycuatroi1/evo-agents/blob/main/docs/hub.md). Only the 11 global
skills (`GLOBAL_SKILLS` in `install.py`, one of them a retired no-op) are published at `--scope global`; the 7 domain-specific
skills (`PROJECT_SKILLS` in `install.py`) are published to their respective Hub projects (`--scope project:<slug>`)
so unrelated harnesses stay lean:

```bash
COMMIT=$(git rev-parse HEAD)
# 10 live global skills; GLOBAL_SKILLS also holds one retired no-op (see AGENTS.md)
for name in create-exec-plan credentials-utils curator execute-plan \
            harness-engineering hub-inbox problem-intake stop-slop update-evo-agents visual-mindmap; do
  evo-agents hub skills publish skills/$name --scope global \
    --source-repo agent-skills --source-commit "$COMMIT"
done

# 7 project-scoped domain skills
evo-agents hub skills publish skills/life-cli --scope project:red-life --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/add-tasks --scope project:red-life --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/speak --scope project:red-life --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/create-slide --scope project:fu-teaching --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/dokploy-cli --scope project:evo-lms --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/dokploy-cli --scope project:evo-agents --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/generate-image --scope project:omelet-blog --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/manim-explainer-video --scope project:omelet-blog --source-repo agent-skills --source-commit "$COMMIT"
evo-agents hub skills publish skills/manim-explainer-video --scope project:fu-teaching --source-repo agent-skills --source-commit "$COMMIT"
```

Each machine, signed in with `evo-agents hub login`, then writes the latest versions into every agent
runtime it has (`claude`, `agents`, `codex`, `cursor`, `gemini`):

```bash
evo-agents hub skills sync --check   # say what would change, write nothing
evo-agents hub skills sync           # install or update every skill the hub lists
evo-agents hub skills sync --adopt   # also take over copies the hub did not write, after a backup
```

Sync changes only directories it wrote itself, and saves a copy under `~/.evo/hub/backups/` before
replacing anything. A copy made by `install.py` or skillfish stays as it is until `--adopt` takes it over.
`evo-agents hub skills list --scope global` shows what is published, and from which commit.

Without the hub, install straight from GitHub:

```bash
npx skillfish add maycuatroi1/agent-skills
```

## Fallback: install.py

`install.py` copies `skills/` into the runtimes of a machine that does not sync from the hub. It preserves
any existing `.evo-hub.json` marker so hub-synced directories stay recognized by `evo-agents hub skills sync`.

`setup.py` only writes `~/.claude/CLAUDE.md`; it never copied a single skill. Without hub sync or
`install.py` the checked-in skills and the ones the agents actually load drift apart in silence - on
2026-07-30 the runtime copy of `harness-engineering` was 5 days behind source and produced 13 findings
that had already been fixed.

```bash
python install.py --check   # compare only, exit 1 and name every file that differs
python install.py           # copy skills/ into ~/.claude/skills/ and ~/.opencode/skills/
```

- Idempotent. `--check` after an install prints `in sync` and exits 0.
- Skips `__pycache__`, `.skillfish.json`, `.evo-hub.json`, `.claude/` and `*.pyc` - runtime-generated, target-side only.
- Compares text files with line endings normalized, so a CRLF checkout on Windows is not reported as drift.
- Backs the target skill up to `<root>/.backup-<timestamp>/` before overwriting anything.
- A runtime whose parent directory is absent (no `~/.opencode`) is skipped out loud, not created.
- `--target claude|opencode`, `--skill NAME` (repeatable) and `--dest PATH` narrow what is touched.

## Setup global style rules

Append style rules (no em-dash / en-dash / smart quotes) to `~/.claude/CLAUDE.md` so every Claude Code session on this machine follows them. Idempotent, safe to re-run on every new device:

```bash
python3 setup.py
```

## Available Skills

| Skill | Description |
|-------|-------------|
| `generate-image` | Generate images using Google Gemini API via omelet CLI |
| `credentials-utils` | Read/list/refresh/sync credentials in the omelet store, all via `evo cred` ([evo-cli](https://github.com/maycuatroi/evo-cli) owns the implementation). Get values by nested key path, list with masked output, refresh Google OAuth tokens, sync across machines via GitHub private repo + `gh` CLI. This skill is a mirror of the `evo cred` surface and ships no scripts |
| `create-slide` | Generate `.pptx` decks from a TypeScript content file via the open-source [`omelet-slide-generator`](https://github.com/maycuatroi1/omelet-slide-generator) (28 layouts, 3 themes, native OMML math, Shiki code highlighting) |
| `dokploy-cli` | Manage Dokploy services (apps, compose, postgres/mysql/mongo/redis, domains, env vars, deploys) via the official [`@dokploy/cli`](https://github.com/Dokploy/cli). 449 commands across 32 groups. One-shot setup: `bash skills/dokploy-cli/scripts/install.sh` (npm install + ~/.omelet.json check + shell rc + smoke test, idempotent) |
| `life-cli` | Personal life management via the [`red-life`](https://github.com/maycuatroi1/red-life) `life` CLI (todo, calendar, plan, journal, people, places, notes, health, fb, zalo, fptchat, mail; Firestore-backed). Compact skill: discovers commands at runtime via `life --help` |
| `add-tasks` | Add todos via the `life` CLI with auto-managed context: fetches the referenced source (Google Sheets CSV export, Docs, GitHub, web), extracts the relevant rows, attaches the link + a self-contained summary to the todo |
| `gitnexus` | Retired on 2026-11-12: GitNexus is no longer used and code intelligence goes through evo-kg. The skill only says so and is hidden from the model; the old instructions are in git history. |
| `harness-engineering` | Analyze, build and maintain an agent harness for a **cluster** of tightly-related repos. Scores the cluster against an 11-dimension rubric (`audit`), finds drift (`doctor`), coordinates changes spanning N repos with an explicit merge order (`plan`), and - the point - watches real sessions and turns each agent stumble into a proposal for the artifact that would have prevented it (`garden`). Built on [Anthropic's harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) and [OpenAI's harness engineering](https://openai.com/index/harness-engineering/) |
| `create-exec-plan` | Investigate project context, ask only decision-bearing clarification questions, and write one complete, validated `plans/active/<slug>.yaml` execution plan. The plan fixes the contract (acceptance criteria, invariants, seam order, checkpoints) and leaves the route to the executor through outcome steps; only irreversible work gets prescribed steps. Supports single-repo and cross-repo work and stops before implementation. In an evo-agents worker author run (`EVO_RUN_KIND=author`) it asks the member with `evo-agents worker ask` decisions and in the run's chat, and puts the plan with `evo-agents worker put`. In a hub harness it reads the project's problems (`evo-agents hub problem list`), names those the plan solves in `problems`, and asks before adding a new one |
| `speak` | Text to speech via [`evo tts`](https://github.com/maycuatroi/evo-cli): Vbee for Vietnamese (realtime `mode: sync`, bulk `mode: async` + polling), OpenAI `gpt-4o-mini-tts` for everything else. Ships the `evo-tts` MCP server (`mcp/tts/server.py`) whose `speak` tool lets an agent hand over a spoken summary through your speakers. One-shot setup: `bash mcp/tts/install.sh` |
| `manim-explainer-video` | Build animated technical explainer videos with [Manim Community](https://www.manim.community/): light theme, Vietnamese narration, real computed numbers, plus a timecoded dubbing script and frame-accurate SRT subtitles. Ships a working scaffold (`scripts/new-video.sh <dir>`) and the macOS workarounds Manim needs to render LaTeX + Vietnamese at all |
| `stop-slop` | Strip AI tells out of English prose. Banned-phrase list (throat-clearing openers, emphasis crutches, business jargon, all adverbs, vague declaratives), structural clichés (binary contrasts, negative listing, dramatic fragmentation, false agency, passive voice), before/after rewrites, and a 5-dimension score with a ship/revise threshold. Ported from [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop) (MIT); no dependencies |
| `curator` | Review a harness from its own recent sessions and turn what they show into proposals with evidence. `scripts/curator.py` reads the Claude Code and Codex transcripts on the machine and counts, without any model, tool errors and their causes, repeated commands and inline scripts, corrections, skills used, and what filled the context; it measures what every session loads before anyone types (instruction files, skill listing, MCP instructions) and flags status written into maps, duplicated rules, unused skills and noisy commands. The agent opens the evidence, proposes context, CLI, skill, rule, hook or permission changes, and records what the person decides; a later review measures the outcome. State stays outside the repo, secrets redacted |
| `update-evo-agents` | Bring evo-agents on this machine up to the tag `nightly`: checks the CLI, the `evo-hub` and `evo-kg` plugins, the worker daemon and the skills, then an `evo-agents-updater` subagent upgrades what is behind. It leaves the CLI alone while this machine's worker is locked on the hub, reports a daemon that updates itself instead of restarting it, and reports each harness whose CI is locked at `evo-ak==X` (harness CI follows nightly; no pull request). `scripts/check.py --notice` in a SessionStart hook says when something is behind |
| `problem-intake` | On request, turn vague context (Messenger and chat.fpt.com through the member's signed-in browser, Outlook, a directory with PDF/DOCX/XLSX attachments, another harness, hub chats) into candidate problems with quoted evidence, promises checked against the knowledge graph, and questions for the people who can answer. Cheap rules before the model, `personal` pieces stay on the machine, results go to the hub with `evo-agents hub intake put`; it never sends a message to anyone |
| `visual-mindmap` | Build a self-contained interactive visual mindmap HTML artifact (`1920x1080` stage) with real company/product logos, cohesive custom flat illustrations packed as compact WebP data URIs (`scripts/pack_assets.py`), organic SVG branches, click-to-inspect source cards, smooth pan/zoom, and a camera-guided Story Tour mode verified in light and dark themes (`scripts/verify_mindmap.py`) |

## Requirements

- [omelet CLI](https://github.com/maycuatroi1/omelet-cli) (`pip install git+https://github.com/maycuatroi1/omelet-cli`) — for `generate-image`
- Google API key for Gemini — for `generate-image`
- `evo` >= 0.12.2 (`pip install evo-cli`, or `python setup.py` here) + `gh` CLI - for `credentials-utils`
- Node.js 18+ (`npx`) — for `create-slide`
- Node.js 18+ + `npm i -g @dokploy/cli` + `~/.omelet.json` (`dokploy_url`, `dokploy_api_key`) — for `dokploy-cli`
- `python3` + `pyyaml` + `git` - for `harness-engineering` (`claude` CLI only for `garden --headless`). Runs on Windows and POSIX.
- `evo-agents` >= 0.2.0 (`uv tool install 'evo-ak>=0.2.0'`), signed in with `evo-agents hub login` - for hub sync, and for `harness-engineering`, `create-exec-plan` and `execute-plan` in a harness whose `harness.yaml` has `hub.project`, where `execute-plan` also needs `evo` >= 0.29.0 (`pip install -U evo-cli`), and `evo-agents` >= 0.13.0 for the plan handoff its subagents read (`evo-agents hub plan handoff`, the evo-hub tool `plan_handoff`), and `evo-agents` >= 0.41.0 for the project's problems that `create-exec-plan` reads and names (`evo-agents hub problem`)
- `gh` CLI, signed in - for `execute-plan` to merge the pull request it opened and wait on a release tag's CI or a deploy run
- Claude Code v2.1.248 or later - for the one-hour prompt cache of `execute-plan`'s `plan-step` subagent (`experimental.cacheTtl` in `skills/execute-plan/agents/plan-step.md`)
- An evo-agents worker daemon >= 0.9.0 - for `create-exec-plan` in an author run; the worker brings `evo-agents worker plan` and `worker put`, and the hub hands the run its own copy of the skill; decisions in an author run need a worker and hub that support them, and the skill falls back to the chat otherwise
- An evo-agents worker >= 0.46.0 - for the reason, the undo and the evidence that `create-exec-plan` and `execute-plan` give each `evo-agents worker ask` (`--recommended-reason`, `--reversible`, `--undo`, `--evidence`); an older worker refuses those flags, and the skills ask again without them
- `python3` 3.9+ and `git` - for `curator` (standard library only; PyYAML used when present to read `harness.yaml`)
- `evo-agents` + `uv` + `git` + the `claude` CLI - for `update-evo-agents` (`python3` 3.9+ for its `scripts/check.py`, stdlib only)
- `evo-agents` >= 0.42.0, signed in, with the writer role on the project - for `problem-intake` (`evo-agents hub intake`)
- macOS + Homebrew (`dvisvgm`, `mupdf-tools`, `ffmpeg`, `texlive`, `font-inter`) + [`uv`](https://github.com/astral-sh/uv) + Python 3.12 - for `manim-explainer-video` (`scripts/setup.sh` installs all of it, idempotent)
- [`uv`](https://github.com/astral-sh/uv) + a Vbee app (`vbee.app_id`, `vbee.token`) and/or `openai_api_key` in the omelet store - for `speak`. `uv` resolves `evo_cli` from the server's PEP 723 metadata, so nothing is installed globally. `ffmpeg` (or any of `mpv`/`vlc`/`afplay`) for playback
- `python3` + `Pillow` (and optional `playwright` + Chrome/Chromium for screenshot QA) - for `visual-mindmap`

## MCP servers

Skills are instructions; these are running servers an agent connects to.

| Server | Path | Tools | Setup |
|--------|------|-------|-------|
| `evo-tts` | `mcp/tts/server.py` | `speak`, `speak_batch`, `list_voices` | `bash mcp/tts/install.sh` |

`evo-tts` is a stdio MCP server with no SDK dependency - plain JSON-RPC, with `evo_cli` declared in
PEP 723 inline script metadata so `uv run --script` resolves it on first run. The installer
smoke-tests `tools/list` and registers the server with Claude Code at user scope.

## License

MIT
