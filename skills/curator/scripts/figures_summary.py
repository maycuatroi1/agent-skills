#!/usr/bin/env python3
"""One screen per lens from `evo-agents hub curator figures --json`, with the traps of each figure flagged.

Usage: evo-agents hub curator figures --json > f.json; figures_summary.py f.json [--lens NAME]
"""
import argparse
import json
import sys


def top(items, n=8):
    return (items or [])[:n]


def short(value, n=140):
    return str(value).replace("\n", " ")[:n]


def section(title):
    print(f"\n== {title}")


def harness(f):
    h = f.get("harness") or {}
    section(f"harness: {h.get('fixed_tokens_per_session')} fixed tokens per session over {h.get('sessions')} sessions")
    for s in h.get("sources", []):
        print(f"  {s['source']:17} {s['tokens']:>9} tokens  share {s['share']}  sessions {s['sessions']}")
    for repo in (h.get("always_loaded") or {}).get("repos", []):
        for fl in repo.get("files", []):
            print(f"  always loaded: {fl['path']} {fl['tokens']} tokens in {fl['sessions']} sessions")
    for b in top(h.get("skill_bodies"), 5):
        print(f"  skill body: {b['skill']} {b['tokens']} tokens in {b['sessions']} sessions")
    for t in top(h.get("tool_output"), 6):
        print(f"  tool output: {t['tool']} {t['tokens']} tokens in {t['sessions']} sessions")


def tools(f):
    section("tool_errors: tools by error count")
    for t in top(sorted(f.get("tools", []), key=lambda t: -t.get("errors", 0)), 8):
        print(f"  {t['tool']:45} {t.get('source')}: {t.get('errors')}/{t.get('calls')} ({t.get('error_rate')})")
    print("  programs (Bash):")
    for p in top(f.get("programs"), 8):
        print(f"    {p['program']:22} errors {p['errors']}/{p['calls']} usage {p.get('usage_errors')} env {p.get('env_errors')}")
    cb = (f.get("sessions") or {}).get("compound_bash")
    if cb:
        print(f"  compound bash: {cb}")


def environment(f):
    section("environment: causes (harness_blocked also counts outputs that only quote a denial: recount with mine_transcripts.py)")
    for e in f.get("environment", []):
        print(f"  {e['cause']:16} {e.get('count')}  runs {top(e.get('runs'), 5)}  e.g. {short((e.get('samples') or [''])[0], 110)}")


def corrections(f):
    items = f.get("corrections", [])
    section(f"corrections: {len(items)} (turn 0 is the opening request, 'Try again' is a retry, same text in several sessions is a fork)")
    seen = {}
    for c in items:
        seen.setdefault(c["text"][:80], []).append(c)
    for text, cs in seen.items():
        turn = cs[0]["evidence"].rsplit(":", 1)[-1]
        flag = "opening" if turn == "0" else ("retry" if text.strip().lower() == "try again" else "")
        print(f"  x{len(cs)} turn {turn} {flag:7} {short(text, 110)}  {cs[0]['evidence']}")


def repeated(f):
    items = f.get("repeated_commands", [])
    section(f"repeated_commands: {len(items)} (sessions here count forks separately and leave runs out: mine_transcripts.py merges forks)")
    for r in top(items, 8):
        print(f"  {r.get('sessions')} sessions x{r.get('times')}  {short(r.get('command'), 120)}")


def skills(f):
    section("skills_memory: loads and snags after each load")
    for s in f.get("skills", []):
        print(f"  {s['skill']:22} sessions {s['sessions']} runs {s['runs']} bash {s['bash']} error_rate {s['error_rate']} "
              f"(baseline {s.get('baseline_error_rate')}) corrections {s['corrections']} runs {s.get('run_outcomes', {}).get('done')} done")
    learned = f.get("learned_skills")
    print(f"  learned_skills: {'none recorded: say why (extractor off or nothing new)' if learned is None else learned}")


def runtime(f):
    r = f.get("runtime") or {}
    s, rn = r.get("sessions") or {}, r.get("runs") or {}
    section("runtime and cost")
    print(f"  sessions: ${s.get('cost_usd')} for {s.get('counted')} (${s.get('cost_per_session')} each); context first p50 "
          f"{(s.get('context') or {}).get('first_p50')}, peak p50 {(s.get('context') or {}).get('peak_p50')}, max "
          f"{(s.get('context') or {}).get('peak_max')}; compactions {(s.get('compactions') or {}).get('total')}")
    for h in top(s.get("heaviest"), 5):
        print(f"    heavy session {h['session'][:8]} ${round(h.get('cost_usd') or 0, 2)} {h.get('messages')} msgs peak {h.get('context_peak')}")
    print(f"  runs: ${rn.get('cost_usd')} ({rn.get('cost_per_run')} each); by kind "
          + ", ".join(f"{k['kind']} {k['runs']} ${round(k['cost_usd'], 1)}" for k in rn.get("by_kind", [])))
    for h in top(rn.get("heaviest"), 5):
        print(f"    heavy run {h['run']} {h.get('plan_id')} ${round(h.get('cost_usd') or 0, 2)}")
    print("  hooks (a timeout can be a cancelled call that waited on the person; open it):")
    for h in r.get("hooks", []):
        if h.get("timed_out") or (h.get("p95_ms") or 0) >= 10000:
            print(f"    {h['hook']:24} p50 {h['p50_ms']}ms p95 {h['p95_ms']}ms max {h['max_ms']}ms timed_out {h['timed_out']} {short(h['command'], 60)}")


def failed(f):
    section("failed_runs and stuck_steps (durations and idle time are not here: run runs_report.py)")
    for fr in f.get("failed_runs", []):
        print(f"  {fr['cause']:12} failed {fr['failed']} lost {fr['lost']} runs {fr['runs']} | {short(fr.get('sample'), 110)}")
    for st in top(f.get("stuck_steps"), 10):
        flag = "  <- a Curator plan: its change may be closed by hand" if st["plan_id"].startswith("curator-") else ""
        print(f"  stuck {st['days']}d {st['plan_id']} step {st['step']} {short(st['title'], 50)}{flag}")


def kg(f):
    k = f.get("kg_health") or {}
    r, e = k.get("retrieval") or {}, (k.get("eval") or {}).get("methods", {}).get("kg_search", {})
    section("kg_health")
    print(f"  lookups {r.get('lookups')} vs searches {r.get('searches')}; empty_rate {r.get('empty_rate')}; grep_after_rate "
          f"{r.get('grep_after_rate')}; edited files ranked in top 5: {r.get('in_top')}/{r.get('edited')}")
    print(f"  eval hit@5 {e.get('hit@5')} recall@5 {e.get('recall@5')} n {e.get('n')}; holdout hit@5 "
          f"{((k.get('eval') or {}).get('holdout') or {}).get('kg_search', {}).get('hit@5')}")
    print(f"  review open: {(k.get('review') or {}).get('open')}")


def clusters(f):
    section("clusters (a huge cluster of 0-message sessions is imported or empty transcripts, not work)")
    for c in top(f.get("clusters"), 8):
        print(f"  {c.get('key'):14} {c.get('sessions')} sessions, {c.get('runs')} runs, {c.get('members')} members: "
              f"{short(c.get('name'), 80)}  {c.get('representative')}")


LENSES = {"harness": harness, "tool_errors": tools, "environment": environment, "corrections": corrections,
          "repeated": repeated, "skills_memory": skills, "runtime": runtime, "failed_runs": failed, "kg_health": kg,
          "clusters": clusters}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file")
    parser.add_argument("--lens", choices=sorted(LENSES))
    args = parser.parse_args()
    data = json.load(open(args.file))
    f = data.get("figures", data)
    print(f"night {data.get('night')} window {data.get('since', '')[:10]}..{data.get('until', '')[:10]} "
          f"({f.get('days')} days); runs {f.get('runs')}; sessions {json.dumps({k: v for k, v in (f.get('sessions') or {}).items() if k != 'compound_bash'})}")
    print(f"lenses the night reviewed: {f.get('lenses')}; facets {f.get('facets', {}).get('analyzed')} analyzed, "
          f"{f.get('facets', {}).get('waiting')} waiting")
    for name, fn in LENSES.items():
        if args.lens in (None, name):
            try:
                fn(f)
            except (KeyError, TypeError) as exc:
                print(f"  ({name}: figure shape changed: {exc})", file=sys.stderr)


if __name__ == "__main__":
    main()
