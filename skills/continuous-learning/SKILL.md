---
name: continuous-learning
description: Retired. Does nothing. The hub Curator is the only learning loop, and corrections go through `evo-agents hub rule`. Do not use this skill to learn from sessions.
allowed-tools: Bash, Read, Edit, Write
---

# Continuous Learning (retired)

This skill is retired. It no longer analyzes sessions, calls a model, or writes any file.

- The Stop hook (`evaluate-session.sh`, `evaluate-session.ps1`) exits 0 at once. A machine that still wires the hook starts no child session.
- `extract_patterns.py` and `curate.py` print a retirement notice and exit 0. They accept any arguments and ignore them.
- The hub Curator is the only learning loop. Use the `curator` skill to review recent sessions and propose changes.
- A correction goes into the hub as a rule: `evo-agents hub rule`.

The folder stays in place so existing machines keep a valid hook path. Remove the Stop hook entry from `~/.claude/settings.json` when you can.
