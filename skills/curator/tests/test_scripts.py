import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, "..", "scripts", f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mine = load("mine_transcripts")
runs = load("runs_report")


class HeadOfTest(unittest.TestCase):
    def test_skips_cd_env_and_timeout(self):
        self.assertEqual(mine.head_of("cd /x && FOO=1 timeout 30 glab api projects/1/pipelines"), "glab api")

    def test_stops_subcommands_at_flags_and_ids(self):
        self.assertEqual(mine.head_of("evo-agents hub run show 6221 --project p"), "evo-agents hub run show")

    def test_routine_reads_are_skipped(self):
        self.assertEqual(mine.head_of("git status && ls -la"), "")

    def test_heredoc_takes_first_project_import(self):
        command = ".venv/bin/python - <<'EOF' 2>&1 | head\nimport json\nfrom acme_cli.access import Hub\nEOF"
        self.assertEqual(mine.head_of(command), "python heredoc import acme_cli.access")

    def test_inline_c_takes_import_even_when_split_on_semicolon(self):
        self.assertEqual(mine.head_of('python3 -c "import json,sys; d=json.load(sys.stdin)"'), "python -c import json")

    def test_env_unset_flag_is_skipped(self):
        self.assertEqual(mine.head_of("env -u HTTPS_PROXY gh api repos/o/r"), "gh api")


class IdleGapsTest(unittest.TestCase):
    def event(self, seq, at, kind="output", body=None):
        return {"seq": seq, "at": at, "kind": kind, "body": body or {}}

    def test_counts_gaps_only_while_running(self):
        events = [
            self.event(1, "2026-01-01T00:00:00Z", "state", {"to": "running"}),
            self.event(2, "2026-01-01T00:01:00Z", body={"input": {"command": "timeout 590 tail -f log"}}),
            self.event(3, "2026-01-01T00:11:00Z"),
            self.event(4, "2026-01-01T00:12:00Z", "state", {"to": "waiting"}),
            self.event(5, "2026-01-01T01:12:00Z", "state", {"to": "running"}),
        ]
        gaps = runs.idle_gaps(events, 5)
        self.assertEqual([g["seq"] for g in gaps], [3])
        self.assertEqual(gaps[0]["minutes"], 10.0)
        self.assertIn("tail -f", gaps[0]["after"])


class SlugTest(unittest.TestCase):
    def test_slug_matches_claude_projects_dir(self):
        self.assertEqual(mine.slug("/Users/a/github/my.harness"), "-Users-a-github-my-harness")


if __name__ == "__main__":
    unittest.main()
