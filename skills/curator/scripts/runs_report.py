#!/usr/bin/env python3
"""Runs of a hub project over a window: failures, slow runs, retries, queue and parked waits, idle gaps.

Usage: runs_report.py [--project P] [--days 7] [--logs 12] [--gap-min 5] [--json]
"""
import argparse
import collections
import datetime as dt
import json
import re
import subprocess
import sys

WORK_KINDS = {"plan", "step", "author", "review", "judge", "task", "chat", "question", "release", "evolve", "replay"}


def hub(args, project):
    cmd = ["evo-agents", "hub", *args]
    if project:
        cmd += ["--project", project]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if out.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}: {out.stderr.strip()[:300]}")
    return json.loads(out.stdout)


def ts(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def fetch_runs(project, since, page=200, max_pages=20):
    runs = []
    for n in range(max_pages):
        data = hub(["run", "list", "--limit", str(page), "--offset", str(n * page), "--json"], project)
        batch = data.get("runs", data) if isinstance(data, dict) else data
        if not batch:
            break
        runs += batch
        oldest = min((ts(r.get("queued_at")) for r in batch if r.get("queued_at")), default=None)
        if oldest and oldest < since:
            break
    return [r for r in runs if r.get("queued_at") and ts(r["queued_at"]) >= since]


def cost(run):
    spend = run.get("spend")
    return (spend or {}).get("cost_usd") or 0 if isinstance(spend, dict) else 0


def chain_minutes(run):
    return (run.get("run_seconds") or 0) / 60


def own_minutes(run, by_id):
    parent = by_id.get(run.get("resume_of_run_id"))
    total = run.get("run_seconds") or 0
    before = (parent or {}).get("run_seconds") or 0
    return (total - before if 0 < before <= total else total) / 60


def chain_root(run, by_id):
    seen = set()
    while run.get("resume_of_run_id") in by_id and run["id"] not in seen:
        seen.add(run["id"])
        run = by_id[run["resume_of_run_id"]]
    return run["id"]


def queue_wait(run):
    start, queued = ts(run.get("started_at")), ts(run.get("queued_at"))
    return (start - queued).total_seconds() / 60 if start and queued else None


def percentile(values, q):
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * q))]


def idle_gaps(events, gap_min):
    running, prev, last_cmd, gaps = False, None, "", []
    for event in events:
        at = ts(event.get("at"))
        body = event.get("body") if isinstance(event.get("body"), dict) else {}
        if prev and at and running:
            gap = (at - prev).total_seconds() / 60
            if gap >= gap_min:
                gaps.append({"seq": event.get("seq"), "minutes": round(gap, 1), "after": last_cmd[:200]})
        if event.get("kind") == "state":
            running = body.get("to") == "running"
        command = find_command(body)
        if command:
            last_cmd = command
        prev = at or prev
    return gaps


def find_command(body):
    stack = [body]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            value = item.get("command")
            if isinstance(value, str) and value.strip():
                return value.replace("\n", " ")
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return ""


def fetch_events(run_id, project):
    data = hub(["run", "logs", str(run_id), "--json"], project)
    return data.get("events", data) if isinstance(data, dict) else data


def report(runs, project, logs, gap_min):
    by_id = {r["id"]: r for r in runs}

    def minutes(run):
        return own_minutes(run, by_id)

    work = [r for r in runs if r.get("kind") in WORK_KINDS]
    out = {"runs": len(runs), "by_kind_state": collections.Counter(f"{r['kind']}:{r['state']}" for r in runs)}
    out["failure_causes"] = collections.Counter(
        f"{r['kind']}:{r.get('failure_cause') or 'none'}" for r in runs if r.get("state") in ("failed", "lost"))
    out["failures"] = [
        {"run": r["id"], "kind": r["kind"], "plan": r.get("plan_id"), "cause": r.get("failure_cause"),
         "minutes": round(minutes(r)), "error": (r.get("error") or "")[:160]}
        for r in sorted(work, key=lambda r: r["id"]) if r.get("state") in ("failed", "lost")]
    alike = collections.defaultdict(list)
    for f in out["failures"]:
        alike[(f["cause"], re.sub(r"\d+", "N", f["error"][:90]))].append(f)
    out["failure_groups"] = [
        {"count": len(fs), "cause": cause, "runs": [f["run"] for f in fs],
         "plans": sorted({f["plan"] for f in fs if f["plan"]}), "error": fs[0]["error"]}
        for (cause, _), fs in sorted(alike.items(), key=lambda kv: -len(kv[1]))]
    durations = {}
    for kind in sorted({r["kind"] for r in work}):
        done = [minutes(r) for r in work if r["kind"] == kind and r.get("state") == "done"]
        if done:
            durations[kind] = {"done": len(done), "p50": round(percentile(done, .5)), "p90": round(percentile(done, .9)),
                               "max": round(max(done))}
    out["minutes_by_kind"] = durations
    chains = collections.defaultdict(list)
    for r in work:
        chains[chain_root(r, by_id)].append(r)
    slowest = []
    for root, rs in chains.items():
        rs.sort(key=lambda r: r["id"])
        last = rs[-1]
        slowest.append({"run": last["id"], "first": root, "runs": len(rs), "kind": last["kind"], "state": last["state"],
                        "chain_minutes": round(max(chain_minutes(r) for r in rs)), "own_minutes": round(minutes(last)),
                        "cap": last.get("timeout_min"), "cost": round(sum(cost(r) for r in rs), 2),
                        "plan": last.get("plan_id") or (last.get("title") or "")[:60], "cause": last.get("failure_cause")})
    out["slowest"] = sorted(slowest, key=lambda s: -s["chain_minutes"])[:15]
    per_plan = collections.defaultdict(list)
    for r in work:
        if r.get("plan_id"):
            per_plan[r["plan_id"]].append(r)
    out["plans_most_runs"] = [
        {"plan": p, "runs": len(rs), "states": dict(collections.Counter(r["state"] for r in rs)),
         "minutes": round(sum(minutes(r) for r in rs)), "cost": round(sum(cost(r) for r in rs), 2)}
        for p, rs in sorted(per_plan.items(), key=lambda kv: -len(kv[1]))[:10] if len(rs) > 1]
    waits = [w for w in (queue_wait(r) for r in work) if w is not None]
    out["queue_wait_minutes"] = {"p50": round(percentile(waits, .5) or 0), "p90": round(percentile(waits, .9) or 0)}
    out["longest_waits"] = [
        {"run": r["id"], "kind": r["kind"], "wait": round(queue_wait(r)), "worker": r.get("worker"),
         "queued": (r.get("queued_at") or "")[:16], "title": (r.get("plan_id") or r.get("title") or "")[:50]}
        for r in sorted((r for r in work if queue_wait(r) is not None), key=lambda r: -queue_wait(r))[:8]]
    out["time_cap_hits"] = [
        {"run": r["id"], "chain_minutes": round(chain_minutes(r)), "own_minutes": round(minutes(r)),
         "resumes": r.get("resume_of_run_id")}
        for r in work if r.get("failure_cause") == "time_cap"]
    parked = []
    for r in work:
        parent = by_id.get(r.get("resume_of_run_id"))
        since_wait = parent and (parent.get("waiting_since") or parent.get("parked_at") or parent.get("finished_at"))
        if since_wait and r.get("queued_at"):
            hours = (ts(r["queued_at"]) - ts(since_wait)).total_seconds() / 3600
            parked.append({"run": r["id"], "resumes": parent["id"], "hours": round(hours, 1),
                           "plan": r.get("plan_id") or (r.get("title") or "")[:50]})
    out["parked_between_resumes"] = sorted(parked, key=lambda x: -x["hours"])[:8]
    out["parked_hours_total"] = round(sum(p["hours"] for p in parked), 1)
    gaps = []
    for r in sorted((r for r in work if r["kind"] in ("plan", "step", "chat", "task")), key=lambda r: -minutes(r))[:logs]:
        try:
            found = idle_gaps(fetch_events(r["id"], project), gap_min)
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
            gaps.append({"run": r["id"], "error": str(exc)[:120]})
            continue
        gaps.append({"run": r["id"], "plan": r.get("plan_id"), "state": r["state"], "minutes": round(minutes(r)),
                     "idle_minutes": round(sum(g["minutes"] for g in found)), "gaps": found[:6]})
    out["idle_gaps"] = gaps
    return out


def print_text(out, days):
    print(f"runs in the last {days} days: {out['runs']}")
    print("by kind:state:", ", ".join(f"{k} {v}" for k, v in sorted(out["by_kind_state"].items())))
    print("failure causes:", ", ".join(f"{k} {v}" for k, v in out["failure_causes"].most_common()) or "none")
    print("minutes of done runs by kind:", json.dumps(out["minutes_by_kind"]))
    print(f"queue wait minutes p50 {out['queue_wait_minutes']['p50']}, p90 {out['queue_wait_minutes']['p90']}")
    caps = [f"#{c['run']} ({c['chain_minutes']}m of the chain, {c['own_minutes']}m its own"
            + (f", resumes #{c['resumes']})" if c["resumes"] else ")") for c in out["time_cap_hits"]]
    print("time cap hits (the cap counts a chain of resumed runs):", ", ".join(caps) or "none")
    print("\nfailed or lost work runs, alike errors together:")
    for g in out["failure_groups"]:
        runs = ", ".join(f"#{r}" for r in g["runs"])
        print(f"  {g['count']} x {g['cause']}: {runs} {g['plans'][:3] if g['plans'] else ''} | {g['error'][:140]}")
    print("\nslowest chains of runs (a resume carries the chain's agent minutes):")
    for s in out["slowest"]:
        chain = f"#{s['first']}..#{s['run']} ({s['runs']} runs)" if s["runs"] > 1 else f"#{s['run']}"
        print(f"  {chain} {s['kind']} {s['state']} chain {s['chain_minutes']}m, last run {s['own_minutes']}m, cap {s['cap']} "
              f"${s['cost']} {s['plan']} {s['cause'] or ''}")
    print("\nplans with more than one run (minutes: each run's own):")
    for p in out["plans_most_runs"]:
        print(f"  {p['plan']}: {p['runs']} runs {p['states']} {p['minutes']}m ${p['cost']}")
    print("\nlongest queue waits:")
    for w in out["longest_waits"]:
        print(f"  #{w['run']} {w['kind']} waited {w['wait']}m on {w['worker']} (queued {w['queued']}) {w['title']}")
    print(f"\nparked between a run and the run that resumed it (decision or timer waits): "
          f"{out['parked_hours_total']} hours in all; longest:")
    for p in out["parked_between_resumes"]:
        print(f"  #{p['run']} resumed #{p['resumes']} after {p['hours']}h {p['plan']}")
    print("\nidle gaps inside the longest runs (no event while running):")
    for g in out["idle_gaps"]:
        if "error" in g:
            print(f"  #{g['run']}: {g['error']}")
            continue
        print(f"  #{g['run']} {g['plan'] or ''} {g['state']} {g['minutes']}m, idle {g['idle_minutes']}m")
        for gap in g["gaps"][:3]:
            print(f"      seq {gap['seq']}: {gap['minutes']}m after: {gap['after'][:150]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--logs", type=int, default=12, help="read the event logs of this many longest runs")
    parser.add_argument("--gap-min", type=float, default=5.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)
    try:
        out = report(fetch_runs(args.project, since), args.project, args.logs, args.gap_min)
    except RuntimeError as exc:
        sys.exit(f"error: {exc}")
    if args.json:
        print(json.dumps(out, default=dict, ensure_ascii=False, indent=1))
    else:
        print_text(out, args.days)


if __name__ == "__main__":
    main()
