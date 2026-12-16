# The sweep

A review that reads only the night's figures sees what the figures count and misses the rest: how long runs took and
where they sat idle, whether the Curator's own changes ever get built, a cluster made of empty imported sessions, the
scripts every session writes again. The sweep looks at every area before anything is ranked, so that the cap of five
proposals limits what is proposed, never what is looked at.

Run the three scripts first: they do the counting the figures do not, in a few seconds, and print a summary small
enough to read. Write each to a file in the scratchpad and read it by section; the evo-hub plugin cuts any tool output
over about 10,000 characters.

```bash
S=<scratchpad>; C=<this skill's directory>/scripts
evo-agents hub curator figures --json > $S/figures.json
python3 $C/figures_summary.py $S/figures.json > $S/figures.txt        # --lens NAME for one section
python3 $C/runs_report.py --days 7 --logs 12 > $S/runs.txt            # hub runs: states, causes, slow, retries, waits, idle gaps
python3 $C/mine_transcripts.py --days 7 > $S/transcripts.txt          # this machine's transcripts of the harness
```

`--days` follows the charter's `review.days`. `runs_report.py` reads `evo-agents hub run list --json` and, for the
longest runs, `evo-agents hub run logs ID --json`; `mine_transcripts.py` reads `~/.claude/projects/<cwd slug>/` (and
`$CLAUDE_CONFIG_DIR`'s) and `~/.codex/sessions/`. Both take `--json`. The transcripts are this machine's only: other
members' sessions are on the hub (`history_clusters`, `digest_list`, `history_sessions`, `transcript_lines`).

## The areas

Every area ends the sweep with one line in the coverage table: a signal (with its numbers), nothing found (with what
was looked at), or not checked (with why). "Not checked" is a fine answer when it says why; a missing line is not.

| Area | Read | Look for |
|---|---|---|
| Context | `figures.txt` harness; the always-loaded files themselves | the share of fixed tokens; long or dated lines in a file every session loads; a memory index whose lines hold facts instead of hooks; skill bodies loaded often |
| Tool errors and denials | figures tools and programs; `transcripts.txt` denials and guard blocks | the same denied command in several conversations, and what the agent did after (asked the person, retried, dropped); a harness doc that points agents at the denied path |
| Environment | figures environment; the failure causes of `runs.txt` | one cause behind many failed runs; whether it is still live today |
| Corrections | figures corrections | real corrections only (see the traps); the same behaviour corrected twice |
| CLI and scripts | `transcripts.txt` shapes and inline project scripts; a subagent over run logs when runs carry the work | a procedure of several calls rebuilt in 3+ conversations or runs; inline Python importing the project's own code; `--help` read again and again |
| Skills and learning | figures skills_memory, `learned_skills`; clusters | a skill with snags above baseline; a workflow repeated with no skill; an empty `learned_skills` and why it is empty |
| Runs | `runs.txt` | time-cap failures and the idle minutes before them; plans with many runs (retries, resumes); alike errors across runs; queue waits on one worker; hours parked between a run and its resume (a decision nobody answers, a criterion the workers cannot meet); a long run whose gaps follow the same wait command |
| Sessions and clusters | figures clusters, `history_clusters`, `digest_list` | a huge cluster of 0-message sessions (imports, empty transcripts): say it is noise and how much it inflates the session counts and clusters; members whose sessions differ from this machine's |
| Cost | figures runtime | sessions whose context peak and message count dominate cost; runs whose cost per merged change stands out |
| Knowledge graph | figures kg_health, `references/kg.md` | lookups against plain searches; edited files the graph did not rank; review queue |
| The Curator itself | `curator changes`, `curator status`, `runs.txt` failures of `curator-*` plans, stuck `curator-*` steps | changes closed "built by hand" one after another (the Builder never builds); a Builder run failing preflight (no credential leased for the repo); a change planned on the wrong repo; findings piling up on one cause with no proposal |

## Reporting the runs

The runs area is the one reviews shorten most, so give it these numbers, copied from the grouped lines of
`runs_report.py` with their run ids rather than counted again by hand: the time-cap hits and the idle minutes before
each; every group of alike failures (count and ids); the plans with the most runs (count and states); queue waits
(p50, p90 and the longest); the hours parked between a run and its resume, longest first; the idle minutes of the
longest runs and the command their gaps followed. A number recounted by hand is the one that comes out wrong.

## Traps of the figures

Each of these misled a review that trusted the count:

- `environment.harness_blocked` counts every tool result that contains the denial sentence, including the review's own
  output that quotes it. Count only results that begin with it (`mine_transcripts.py` does).
- `repeated_commands` counts forks of one conversation (same first message) as separate sessions and leaves runs out.
  A list topped by one conversation's commands says nothing about repetition.
- `corrections` matches words: turn 0 is the opening request, "Try again" is a retry after an error, the same text in
  three sessions is a fork. Read the turn before each one that remains.
- A hook `timed_out` can be a call the person cancelled while a permission prompt waited (`hook_cancelled`), not a slow
  hook. Open the transcript line before proposing anything about the hook.
- `failed_runs` lists failures, not slowness: a run that sat idle for an hour and then finished, or hit its time cap
  in a later resumed run, shows only in durations and event gaps.
- A cap is counted over a chain of resumed runs: a run can fail on the time cap forty minutes after it started.
- `learned_skills: null` means nothing extracts skills any more, not that nothing is worth learning: say so.
- Session counts include imported or empty transcripts until they are left out: check the largest cluster before
  quoting how many sessions the harness had.
- Every count under ten: open every item before writing the number. A merge that was really a tag push, or two
  denials of one retried call, changes the finding.

## Delegating

The sweep's scripts are cheap; reading forty run logs or a week of transcripts for one question is not. Hand a wide
read to a subagent with a narrow brief: the question, the files or runs, the scripts' output so far, what to leave out
(forks, routine reads), and the report's shape (a table of candidates with evidence specs). Check two of its pieces of
evidence yourself before recording anything it found.
