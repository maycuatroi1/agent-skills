#!/usr/bin/env python3
"""This machine's Claude Code transcripts of one harness: forks merged, auto-mode denials, guard blocks, repeated
command shapes, --help reads, slow hooks, and Codex rollouts that only import other agents' sessions.

Usage: mine_transcripts.py [--cwd DIR] [--days 7] [--min-groups 3] [--json]
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

DENIAL = "Permission for this action was denied"
GUARD = "<tool_use_error>Blocked"
ROUTINE = {"git status", "git diff", "git log", "git show", "git fetch", "git add", "git commit", "git push",
           "ls", "cat", "grep", "rg", "sed", "head", "tail", "wc", "echo", "find", "pwd", "cd", "awk", "cut", "sort",
           "true", "test", "printf", "date", "sleep", "mkdir", "cp", "mv", "rm", "jq", "xargs", "tr", "uniq", "diff",
           "export", "for", "do", "done", "if", "then", "fi", "while", "until", "case", "esac", "set", "source", "which",
           "continue", "break", "local", "return", "exit", "[", "[[", "{", "}", "git", "def", "else", "elif"}
STDLIB = set(getattr(sys, "stdlib_module_names", ())) | {"json", "re", "os", "sys"}


def slug(path):
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(path))


def transcript_dirs(cwd):
    roots = {os.path.expanduser("~/.claude")}
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        roots.add(os.path.expanduser(os.environ["CLAUDE_CONFIG_DIR"]))
    dirs = []
    for root in roots:
        d = os.path.join(root, "projects", slug(cwd))
        if os.path.isdir(d) and os.path.realpath(d) not in {os.path.realpath(x) for x in dirs}:
            dirs.append(d)
    return dirs


def ts(value):
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(x.get("text", "") for x in content if isinstance(x, dict))
    return str(content or "")


def first_import(code):
    found = ""
    for m in re.finditer(r"(?:^|[;\s\"'])(?:from ([\w.]+) import|import ([\w.]+))", code):
        module = m.group(1) or m.group(2)
        if module.split(".")[0] not in STDLIB:
            return f"import {module}"
        found = found or f"import {module}"
    return found


def rollout_head(path):
    try:
        if path.endswith(".zst"):
            if not shutil.which("zstd"):
                return None
            out = subprocess.run(["zstd", "-dcq", path], capture_output=True, timeout=20)
            return b"".join(out.stdout.splitlines(keepends=True)[:4]).decode(errors="replace")
        with open(path, errors="replace") as fh:
            return "".join(fh.readline() for _ in range(4))
    except (OSError, subprocess.TimeoutExpired):
        return None


def stdlib_python(shape):
    if not shape.startswith("python"):
        return False
    module = shape.split(" import ", 1)[1].split(".")[0] if " import " in shape else ""
    return not module or module in STDLIB


def head_of(command):
    body = command.strip()
    heredoc_import = ""
    m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*)", body, re.S)
    if m:
        heredoc_import = first_import(m.group(2))
        body = body[:m.start()]
    for segment in re.split(r"&&|\|\||;|\||\n", body):
        try:
            words = shlex.split(segment, posix=True)
        except ValueError:
            words = segment.split()
        while words and (re.match(r"^[A-Z_][A-Z0-9_]*=", words[0]) or words[0] in {"timeout", "env", "nohup", "sudo",
                                                                                  "time", "exec"}):
            words = words[1:]
            while words and (re.match(r"^\d+[smh]?$", words[0]) or words[0].startswith("-")):
                words = words[2:] if words[0] in {"-u", "-k", "-s"} else words[1:]
        if not words:
            continue
        prog = os.path.basename(words[0])
        if prog in {"python", "python3"} or prog.endswith("/python"):
            rest = [w for w in words[1:] if not w.startswith("-") or w in {"-c", "-m"}]
            if rest[:1] == ["-m"] and len(rest) > 1:
                return f"python -m {rest[1]}"
            if rest[:1] == ["-c"]:
                return f"python -c {first_import(body)}".strip()
            if heredoc_import:
                return f"python heredoc {heredoc_import}"
            script = next((w for w in rest if w.endswith(".py")), "")
            return f"python {os.path.basename(script)}".strip()
        parts = [prog]
        for w in words[1:]:
            if not re.fullmatch(r"[a-z][a-z-]*", w) or len(parts) >= 4:
                break
            parts.append(w)
        key = " ".join(parts)
        if key in ROUTINE or prog in ROUTINE:
            continue
        return key
    return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cwd", default=os.getcwd())
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--min-groups", type=int, default=3)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)
    files = [f for d in transcript_dirs(args.cwd) for f in glob.glob(os.path.join(d, "*.jsonl"))
             if os.path.getmtime(f) >= since.timestamp()]

    sessions, first_msg = {}, {}
    denials, guards, helps, slow_hooks = [], [], collections.Counter(), []
    shapes = collections.defaultdict(lambda: {"calls": 0, "sessions": set(), "evidence": []})
    for path in files:
        sid = os.path.basename(path)[:-6]
        uses, calls_in_window = {}, 0
        with open(path, errors="replace") as fh:
            for line_no, raw in enumerate(fh, 1):
                try:
                    entry = json.loads(raw)
                except ValueError:
                    continue
                when = ts(entry.get("timestamp", ""))
                if entry.get("type") == "user" and sid not in first_msg:
                    content = (entry.get("message") or {}).get("content")
                    if isinstance(content, str) or (isinstance(content, list) and any(
                            isinstance(b, dict) and b.get("type") == "text" for b in content)):
                        first_msg[sid] = text_of(content).strip()[:400]
                attachment = entry.get("attachment") or {}
                if (when and when >= since and str(attachment.get("type", "")).startswith("hook")
                        and attachment.get("durationMs", 0) > 20000):
                    slow_hooks.append({"type": attachment.get("type"), "hook": attachment.get("hookName"),
                                       "ms": attachment.get("durationMs"), "evidence": f"transcript:{sid}:{line_no}"})
                content = (entry.get("message") or {}).get("content")
                if not isinstance(content, list) or not when or when < since:
                    continue
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "tool_use":
                        uses[block.get("id")] = (line_no, block)
                        calls_in_window += 1
                        command = (block.get("input") or {}).get("command")
                        if block.get("name") == "Bash" and isinstance(command, str):
                            if re.search(r"(^|\s)(--help|-h)(\s|$)", command):
                                helps[head_of(command.split("--help")[0]) or command.split()[0]] += 1
                            key = head_of(command)
                            if key:
                                s = shapes[key]
                                s["calls"] += 1
                                s["sessions"].add(sid)
                                if len(s["evidence"]) < 4 and sid not in {e.split(":")[1] for e in s["evidence"]}:
                                    s["evidence"].append(f"transcript:{sid}:{line_no}")
                    elif block.get("type") == "tool_result":
                        result = text_of(block.get("content")).strip()
                        if not (result.startswith(DENIAL) or result.startswith(GUARD)):
                            continue
                        use_line, use = uses.get(block.get("tool_use_id"), (0, {}))
                        inp = use.get("input") or {}
                        command = inp.get("command") or inp.get("description") or json.dumps(inp)[:200]
                        reason = re.search(r"Reason: \[([^\]]+)\]", result)
                        item = {"tool": use.get("name"), "head": head_of(command) if use.get("name") == "Bash" else use.get("name"),
                                "reason": reason.group(1) if reason else result[:80], "command": command[:160].replace("\n", " "),
                                "evidence": f"transcript:{sid}:{line_no}"}
                        (denials if result.startswith(DENIAL) else guards).append(item)
        if calls_in_window:
            sessions[sid] = calls_in_window

    group_of, groups = {}, {}
    for sid in sessions:
        msg = first_msg.get(sid, "")
        key = msg if len(msg) >= 40 else sid
        group_of[sid] = groups.setdefault(key, sid)
    forks = len(sessions) - len(set(group_of.values()))

    def groups_of(sids):
        return {group_of.get(s, s) for s in sids}

    repeated = sorted(
        ({"shape": k, "calls": v["calls"], "groups": len(groups_of(v["sessions"])), "evidence": v["evidence"]}
         for k, v in shapes.items() if len(groups_of(v["sessions"])) >= args.min_groups and not stdlib_python(k)),
        key=lambda x: (-x["groups"], -x["calls"]))[:30]
    inline = sorted(
        ({"shape": k, "calls": v["calls"], "groups": len(groups_of(v["sessions"])), "evidence": v["evidence"]}
         for k, v in shapes.items()
         if k.startswith("python") and " import " in k and k.split(" import ")[1].split(".")[0] not in STDLIB),
        key=lambda x: (-x["groups"], -x["calls"]))[:10]
    denial_groups = collections.defaultdict(list)
    for d in denials:
        denial_groups[d["head"] or d["tool"]].append(d)

    codex = collections.Counter()
    codex_total = 0
    for path in glob.glob(os.path.expanduser("~/.codex/sessions/**/rollout-*.jsonl*"), recursive=True):
        if os.path.getmtime(path) < since.timestamp():
            continue
        codex_total += 1
        headlines = rollout_head(path)
        if headlines is None:
            continue
        if "external-import-turn" in headlines:
            cwd = re.search(r'"cwd":"([^"]*)"', headlines.replace('": "', '":"'))
            codex[cwd.group(1) if cwd else "?"] += 1

    out = {
        "sessions_with_calls": len(sessions), "forks_merged": forks, "groups": len(set(group_of.values())),
        "denials": {k: {"calls": len(v), "groups": len(groups_of(e["evidence"].split(":")[1] for e in v)),
                        "reasons": dict(collections.Counter(e["reason"] for e in v)),
                        "examples": [{"command": e["command"], "evidence": e["evidence"]} for e in v[:3]]}
                    for k, v in sorted(denial_groups.items(), key=lambda kv: -len(kv[1]))},
        "guard_blocks": [{"command": g["command"], "evidence": g["evidence"]} for g in guards[:10]],
        "guard_block_count": len(guards),
        "repeated_shapes": repeated,
        "inline_scripts_importing_project_code": inline,
        "help_reads": dict(helps.most_common(10)),
        "slow_hooks": slow_hooks[:10],
        "codex_rollouts_in_window": codex_total,
        "codex_import_only_by_cwd": dict(codex.most_common(8)),
    }
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    print(f"transcripts with tool calls in the last {args.days} days: {out['sessions_with_calls']} "
          f"({out['forks_merged']} forks merged into {out['groups']} conversations)")
    print(f"\nauto-mode denials: {len(denials)}")
    for k, v in out["denials"].items():
        print(f"  {k}: {v['calls']} calls in {v['groups']} conversations {v['reasons']}")
        for e in v["examples"][:2]:
            print(f"      {e['evidence']} {e['command'][:110]}")
    print(f"\nharness guard blocks: {len(guards)}")
    for g in out["guard_blocks"][:5]:
        print(f"  {g['evidence']} {g['command'][:110]}")
    print(f"\ncommand shapes in {args.min_groups}+ conversations (routine reads and stdlib-only inline Python left out):")
    for r in repeated:
        print(f"  {r['groups']:3} conv {r['calls']:4} calls  {r['shape']}  {' '.join(r['evidence'][:2])}")
    print("\ninline Python importing project code (a CLI the sessions lack):")
    for r in inline:
        print(f"  {r['groups']:3} conv {r['calls']:4} calls  {r['shape']}  {' '.join(r['evidence'][:2])}")
    print("\n--help reads:", ", ".join(f"{k} {v}" for k, v in out["help_reads"].items()) or "none")
    print(f"\nhook entries over 20 s: {len(slow_hooks)}")
    for h in slow_hooks[:5]:
        print(f"  {h['type']} {h['hook']} {h['ms'] // 1000}s {h['evidence']}")
    print(f"\ncodex rollouts in window: {codex_total}, import-only by cwd: {out['codex_import_only_by_cwd'] or 'none'}")


if __name__ == "__main__":
    main()
