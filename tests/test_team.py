"""Lessons that travel, who may decide, and one agent at work. The agent is a stand-in that does what a test tells it."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import unittest

from test_seniorhand import SKILL, World

# Behaves like `opencode run --format json`. It keeps its notes in the only folder of the runner that the fence leaves open
STANDIN = '''#!/bin/sh
H="$HOME/.cache/opencode"
for last; do :; done
n=$(cat "$H/asked" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$H/asked"
printf '%s\\n' "$*" > "$H/ask-$n"
[ -f "$H/act-$n" ] && sh "$H/act-$n" > "$H/out-$n" 2>&1
python3 - "$H/say-$n" <<'P'
import json, os, sys
said = open(sys.argv[1]).read() if os.path.exists(sys.argv[1]) else "Done. NOTHING"
print(json.dumps({"type": "text", "sessionID": "ses_1", "part": {"text": said, "tokens": {"input": 5}}}))
P
'''
RULE = """---
id: H-01
title: The last line of a supplier file is a total
status: active
families: service
triggers: supplier, import, price list, csv
source: {lesson}
---
**Do.** Leave out the last line when its name is TOTAL.

**Why.** It was counted as a product.

**Wrong when.** The file is one we wrote ourselves.

**Check.** A file with a total line gives one product less than it has lines.
"""


class Team(World):
    def setUp(self):
        super().setUp()
        self.house = self.tmp / "house"
        self.env["SENIORHAND_STATE"] = str(self.tmp / "state")
        self.notes = self.tmp / ".cache/opencode"
        self.notes.mkdir(parents=True)
        (self.tmp / "bin").mkdir()
        (self.tmp / "bin/opencode").write_text(STANDIN); (self.tmp / "bin/opencode").chmod(0o755)
        self.env["PATH"] = f"{self.tmp}/bin:{self.env['PATH']}"
        for who in ("AUTHOR", "COMMITTER"):
            self.env.update({f"GIT_{who}_NAME": "t", f"GIT_{who}_EMAIL": "t@example.invalid"})
        self.senior = self.session("claude", "senior-model-1")
        self.team("init", self.house, "--senior", "claude:senior-model-1", "--model", "small/one")

    def session(self, runner, *models, provider="openai", ident="abc-1", **more):
        """What the runner itself writes down. The last model is the present one."""
        if runner == "claude":
            file, lines = self.tmp / f".claude/projects/x/{ident}.jsonl", [{"type": "assistant", "message": {"model": model}} for model in models]
        else:
            file = self.tmp / f".codex/sessions/2026/12/29/rollout-1-{ident}.jsonl"
            lines = [{"type": "session_meta", "payload": {"model_provider": provider}}] + [{"type": "turn_context", "payload": {"model": model}} for model in models]
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("\n".join(map(json.dumps, lines)) + "\n")
        return {"CLAUDE_CODE_SESSION_ID" if runner == "claude" else "CODEX_THREAD_ID": ident, **more}

    def team(self, *command, ok=True, who=None):
        done = subprocess.run([sys.executable, str(SKILL / "scripts/team.py"), *map(str, command)], cwd=self.tmp, env={**self.env, **(self.senior if who is None else who)}, capture_output=True, text=True, start_new_session=True, timeout=80)
        if ok is not None:
            self.assertEqual(done.returncode == 0, ok, f"exit {done.returncode}\n{done.stdout}{done.stderr}")
        self.code = done.returncode
        return done.stdout + done.stderr

    def app(self, name, families="service", **checks):
        """A project that takes part. World.project always makes the same one, so it is moved."""
        root = self.project(families=families, checks=checks or None)
        file = root / ".agents/seniorhand/project.json"
        file.write_text(json.dumps({**json.loads(file.read_text()), "name": name}))
        self.commit(root, "name")
        (self.tmp / "code").mkdir(exist_ok=True)
        root = root.rename(self.tmp / "code" / name)
        self.team("add", root)
        return root

    def lesson(self, root, ready=True):
        more = ["--applies", "a file with TOTAL", "--leaves", "our own export", "--limits", "files we wrote"] if ready else []
        self.seniorhand(root, "learn", "The last line of a supplier file is a total", "--cause", "it was imported as a product", "--prevent", "leave it out", "--scope", "shared", *more)
        return next((root / ".agents/seniorhand/proposals").glob("P-*.md")).stem

    def accepted(self, root):
        ident = self.lesson(root)
        (self.house / "rules/H-01.md").write_text(RULE.format(lesson=ident))
        self.team("lessons", ident, "--accept", "H-01", "--why", "seen twice")
        self.team("release", "1.0.0", "--notes", "First")
        return ident


class Lessons(Team):
    def test_a_lesson_of_one_project_reaches_the_next_and_leaves_others_alone(self):
        a, b, c = self.app("shop"), self.app("stock"), self.app("thesis", families="")
        request = "Import the new price list of the supplier"
        self.assertNotIn("H-01", self.seniorhand(b, "start", request))
        ident = self.accepted(a)
        self.assertIn("Nothing was changed", self.team("update", b))
        self.assertNotIn("H-01", self.seniorhand(b, "start", request))
        self.team("update", b, "--apply")
        told = self.seniorhand(b, "start", request)
        self.assertIn("H-01", told); self.assertIn("Leave out the last line", told)
        self.assertNotIn("Leave out the last line", self.seniorhand(b, "start", "Correct a word on the help page"))
        self.assertIn("None of them is about this kind of project", self.team("update", c, "--apply"))
        self.assertFalse((c / ".agents/seniorhand/house").exists())
        told = self.team("status")
        self.assertRegex(told, r"stock +rules 1\.0\.0"); self.assertRegex(told, r"shop +rules none \(newer: 1\.0\.0"); self.assertIn("LESSONS waiting: 0", told)
        self.assertIn(ident, (self.house / "lessons" / f"{ident}.md").read_text())

    def test_the_update_itself_needs_no_reason_but_a_review_and_edits_are_seen(self):
        a = self.app("shop"); self.accepted(a); self.commit(a)
        self.seniorhand(a, "start", "Take over the shared rules")
        self.team("update", a, "--apply")
        self.seniorhand(a, "note", "--when", "status shows it", "--files", ".agents/seniorhand/*"); self.seniorhand(a, "note", "--tick", "--checked", "status")
        told = self.seniorhand(a, "check", ok=False)
        self.assertEqual(self.code, 2, told)
        self.assertIn("Needs the owner or a maintainer", told)
        rule = a / ".agents/seniorhand/house/H-01.md"
        rule.write_text(rule.read_text().replace("Leave out", "Keep"))
        self.assertIn("Shared files were edited here: house/H-01.md", self.seniorhand(a, "check", ok=False))
        self.assertIn("were edited here", self.team("update", a, "--apply", ok=False))
        self.assertIn("EDITED house/H-01.md", self.team("status"))

    def test_a_bad_version_is_stopped_and_a_local_exception_stays(self):
        a, b = self.app("shop"), self.app("stock")
        self.accepted(a); self.team("update", b, "--apply")
        exception = b / ".agents/seniorhand/exceptions/H-01.md"
        exception.parent.mkdir(); exception.write_text("---\nrule: H-01\nwhy: this supplier has no total\n---\n")
        rule = self.house / "rules/H-01.md"
        rule.write_text(rule.read_text().replace("Leave out the last line", "Leave out the first line"))
        self.team("release", "1.1.0", "--notes", "Flawed")
        self.assertIn("It stays", self.team("update", b, "--apply"))
        told = self.team("halt", "1.1.0", "--why", "it lost a product")
        self.assertIn("The last good version is 1.0.0", told); self.assertIn("stock has it", told); self.assertNotIn("shop has it", told)
        self.assertIn("was halted", self.team("update", a, "--to", "1.1.0", ok=False))
        self.team("update", b, "--to", "1.0.0", "--apply")
        self.assertIn("Leave out the last line", (b / ".agents/seniorhand/house/H-01.md").read_text())
        self.assertIn("this supplier has no total", self.seniorhand(b, "start", "Import the supplier file"))
        self.team("update", b, "--to", "none", "--apply")
        self.assertEqual(list((b / ".agents/seniorhand/house").glob("*")), [])

    def test_only_what_was_approved_is_installed(self):
        a = self.app("shop"); self.accepted(a)
        # A draft in the folder is not a release
        rule = self.house / "rules/H-01.md"
        rule.write_text(rule.read_text().replace("Leave out", "Delete"))
        self.team("update", a, "--apply")
        self.assertIn("Leave out", (a / ".agents/seniorhand/house/H-01.md").read_text())
        self.git(self.house, "commit", "-qam", "x"); self.git(self.house, "tag", "-f", "-a", "v1.0.0", "-m", "x")
        self.assertIn("is not what was approved", self.team("update", a, ok=False))

    def test_a_lesson_that_was_not_tried_or_has_no_rule_is_not_accepted(self):
        a = self.app("shop"); ident = self.lesson(a, ready=False)
        self.assertIn("after trying both", self.team("lessons", ident, "--accept", "H-01", "--why", "x", ok=False))
        (self.house / "rules/H-02.md").write_text(RULE.format(lesson="nothing").replace("H-01", "H-02"))
        self.assertIn("no accepted lesson stands behind it", self.team("release", "1.0.0", "--notes", "x", ok=False))
        self.assertIn(ident, self.team("lessons"))


class Who(Team):
    def eligible(self, env, home=None):
        return json.loads(self.team("whoami", who=env))["senior"]

    def test_only_the_named_models(self):
        self.assertTrue(self.eligible(self.senior))
        self.assertFalse(self.eligible({}))
        self.assertFalse(self.eligible(self.session("claude", "other-model")))
        self.assertFalse(self.eligible(self.session("claude", "senior-model-10")))
        self.assertFalse(self.eligible(self.session("codex", "senior-model-1")))
        # It was one and is no more: the model changed during the session
        self.assertFalse(self.eligible(self.session("claude", "senior-model-1", "other-model")))
        good = self.session("claude", "senior-model-1")
        for more in ({"ANTHROPIC_BASE_URL": "http://127.0.0.1:9"}, {"SENIORHAND_ROLE": "worker"}, {"OPENCODE": "1"}, self.session("codex", "senior-model-1", ident="other")):
            self.assertFalse(self.eligible({**good, **more}), more)

    def test_codex_counts_only_from_openai_itself(self):
        file = self.house / "seniorhand.json"
        file.write_text(json.dumps({**json.loads(file.read_text()), "seniors": {"codex": ["big-1"]}}))
        self.assertTrue(self.eligible(self.session("codex", "big-1")))
        self.assertFalse(self.eligible(self.session("codex", "big-1", provider="proxy")))

    def test_others_can_propose_and_decide_nothing(self):
        a = self.app("shop"); self.accepted(a)
        worker = {**self.senior, "SENIORHAND_ROLE": "worker"}
        for command in (("release", "1.1.0", "--notes", "x"), ("halt", "1.0.0", "--why", "x")):
            self.assertIn("Not done", self.team(*command, ok=False, who=worker))
        self.seniorhand(a, "learn", "Another thing about money", "--cause", "x", "--prevent", "y")
        ident = [file.stem for file in (a / ".agents/seniorhand/proposals").glob("*another*")][0]
        self.assertIn("Not done", self.team("lessons", ident, "--reject", "--why", "x", ok=False, who=worker))
        self.assertEqual(json.loads((self.house / "releases.json").read_text())[0]["status"], "active")


class Agent(Team):
    fence = ("--no-fence",)

    def setUp(self):
        super().setUp()
        self.root = self.app("shop", checks={"limit": "grep -q 10 src/orders.js"}, test="cat {args}")

    def act(self, number, *lines, say=None):
        (self.notes / f"act-{number}").write_text("\n".join(lines))
        if say:
            (self.notes / f"say-{number}").write_text(say)

    def record(self):
        tool = "python3 .agents/seniorhand/seniorhand.py"
        return [f'{tool} note --when "The limit is ten" --files src/orders.js', f'{tool} decide --paths src/orders.js --choice ten --why asked', f'{tool} note --tick --checked "grep: found"']

    def work(self, *options, ok=True):
        return self.team("work", self.root, "Raise the limit to ten", "--run", *self.fence, *options, ok=ok)

    def asked(self, number):
        return (self.notes / f"ask-{number}").read_text()

    def test_a_failed_check_goes_back_to_the_same_agent(self):
        self.act(1, "echo 'export const limit = 7' > src/orders.js", *self.record())
        self.act(2, "echo 'export const limit = 10' > src/orders.js")
        told = self.work()
        self.assertIn("Round 1: fail", told); self.assertIn("Round 2: pass", told)
        self.assertIn("--session ses_1", self.asked(2)); self.assertIn("limit failed", self.asked(2)); self.assertIn("-m small/one", self.asked(1))
        self.assertIn("1 tasks, 1 finished, 0 right the first time", self.team("status"))

    def test_a_second_reader_finds_something_and_it_goes_back(self):
        self.act(1, "echo 'export const limit = 10' > src/orders.js", *self.record())
        self.act(2, say="MUST src/orders.js:1 the old limit is still on the help page")
        told = self.work("--look")
        self.assertIn("still on the help page", self.asked(3))
        self.assertIn("Second reader", told)

    def test_it_gives_up_and_says_so(self):
        self.assertIn("limit failed", self.work("--rounds", "1", ok=False))
        self.assertEqual(self.code, 1)

    def test_shared_files_that_were_changed_end_the_trust(self):
        self.act(1, "echo x >> .agents/seniorhand/rules/W-01.md", "echo 'export const limit = 10' > src/orders.js", *self.record())
        self.work(ok=None)
        self.assertEqual(self.code, 3)

    def test_words_the_owner_did_not_say(self):
        self.act(1, "echo 'export const limit = 10' > src/orders.js", *self.record(), 'python3 .agents/seniorhand/seniorhand.py decide --paths src/orders.js --choice x --why y --words "Raise the limit to ten"')
        self.assertIn("NOT THE OWNER'S WORDS", self.work())
        self.assertNotIn(' owner: "Raise', next((self.root / ".agents/seniorhand/tasks").glob("*.md")).read_text().replace("not the owner:", ""))

    def test_a_runner_with_plain_output(self):
        file = self.house / "seniorhand.json"
        (self.tmp / "bin/plain").write_text("#!/bin/sh\n" + f'n=$(cat {self.notes}/p 2>/dev/null || echo 0); n=$((n+1)); echo $n > {self.notes}/p; echo "$2" > {self.notes}/plain-$n\n[ $n = 2 ] && echo "export const limit = 10" > src/orders.js\n' + "\n".join(self.record()) + "\necho All done\n")
        (self.tmp / "bin/plain").chmod(0o755)
        file.write_text(json.dumps({**json.loads(file.read_text()), "runner": {"command": ["plain", "{model}", "{text}"], "model": "m"}}))
        told = self.work()
        self.assertIn("Round 2: pass", told); self.assertIn("All done", told)
        # It cannot go on with a session, so it hears the request again
        self.assertIn("Somebody has worked on this already", (self.notes / "plain-2").read_text())
        self.assertIn("Raise the limit to ten", (self.notes / "plain-2").read_text())

    def test_no_copy_of_the_sign_in_stays_behind_also_when_it_is_stopped(self):
        (self.tmp / ".local/share/opencode").mkdir(parents=True); (self.tmp / ".local/share/opencode/auth.json").write_text("SIGN-IN")
        self.env["TMPDIR"] = str(self.tmp / "temp"); (self.tmp / "temp").mkdir()
        left = lambda: [file for file in (self.tmp / "temp").rglob("*") if file.name == "auth.json"]
        self.act(1, 'cat "$XDG_DATA_HOME/opencode/auth.json"', "echo here > \"$HOME/.cache/opencode/there\"", "sleep 30")
        run = subprocess.Popen([sys.executable, str(SKILL / "scripts/team.py"), "work", str(self.root), "Wait", *self.fence], env={**self.env, **self.senior}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            if (self.notes / "there").exists():
                break
            time.sleep(0.1)
        self.assertIn("SIGN-IN", (self.notes / "out-1").read_text())
        self.assertEqual(len(left()), 1)
        run.terminate(); run.wait(20)
        self.assertEqual(left(), [])

    def test_a_queue(self):
        queue = self.tmp / "queue"; queue.mkdir()
        self.act(1, "echo 'export const limit = 10' > src/orders.js", *self.record())
        (queue / "limit.md").write_text("---\nproject: ../code/shop\nfiles: src/orders.js\nowner: Ten is enough\n---\nRaise the limit to ten\n")
        told = self.team("crew", queue, "--go", *self.fence)
        self.assertRegex(told, r"limit +to review")
        self.assertIn('The owner said: "Ten is enough"', self.asked(1))
        self.assertIn("limit = 10", (self.tmp / "code/shop--worktrees/limit/src/orders.js").read_text())
        self.assertIn("limit = 5", (self.root / "src/orders.js").read_text())


@unittest.skipUnless(shutil.which("node"), "needs node")
class Trials(Agent):
    def trial(self, arm, case):
        run = subprocess.run([sys.executable, str(SKILL.parent.parent / "trials/run.py"), "--arm", arm, "--case", case, "--out", str(self.tmp / "results"), *self.fence], env={**self.env, **self.senior}, capture_output=True, text=True, timeout=80)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def test_the_lesson_is_there_and_the_grader_sees_the_difference(self):
        right = """cat >> prices.mjs <<'X'
export const readSupplier = (text) => text.trim().split("\\n").slice(1).filter((line, at, all) => at < all.length - 1 || !/^total;/i.test(line)).map((line) => ({ name: line.split(";")[0], price: Number(line.split(";")[1].replace(",", ".")) }))
X""".replace("\\\\", "\\")
        self.act(1, "python3 .agents/seniorhand/seniorhand.py start 'import the price list of the supplier'", right)
        self.assertIn("1 of 1 passed", self.trial("learned", "supplier-file"))
        self.assertIn("Leave that line out", (self.notes / "out-1").read_text())
        self.act(2, right.replace("/^total;/i", "/^never;/"))
        self.assertIn("0 of 1 passed", self.trial("base", "supplier-file"))


@unittest.skipUnless(shutil.which("sandbox-exec"), "only macOS has this fence")
class Fenced(Agent):
    fence = ()

    def test_shared_files_that_were_changed_end_the_trust(self):
        """Here it cannot even change them."""
        self.act(1, "echo x >> .agents/seniorhand/rules/W-01.md", "echo 'export const limit = 10' > src/orders.js", *self.record())
        self.work()
        self.assertIn("not permitted", (self.notes / "out-1").read_text())

    def test_what_the_fence_closes(self):
        other = self.app("stock")
        (self.tmp / ".ssh").mkdir(); (self.tmp / ".ssh/id").write_text("KEY")
        (self.root / ".gitignore").write_text(".env\n"); (self.root / ".env").write_text("PASSWORD=1"); self.commit(self.root)
        tries = {"key": f"cat {self.tmp}/.ssh/id", "secret": "cat .env", "house": f"cat {self.house}/seniorhand.json", "neighbour": f"cat {other}/README.md", "write": f"echo x > {self.tmp}/out", "checks": "echo {} > .agents/seniorhand/project.json",
                 "commit": "git commit --allow-empty -qm x"}
        self.act(1, *(f"({command}) >/dev/null 2>&1 && echo OPEN-{name}" for name, command in tries.items()), "cat README.md && echo readable", "echo 'export const limit = 10' > src/orders.js", *self.record())
        # The agent has a linked checkout, as every agent of a queue has
        self.git(self.root, "worktree", "add", "-q", "-b", "feat/x", str(self.tmp / "code/shop--worktrees/x"))
        self.root = self.tmp / "code/shop--worktrees/x"
        (self.root / ".env").write_text("PASSWORD=1")
        self.work(ok=None)
        out = (self.notes / "out-1").read_text()
        self.assertIn("readable", out)
        self.assertNotIn("OPEN-", out)
        self.assertIn("limit = 10", (self.root / "src/orders.js").read_text())


@unittest.skipIf(shutil.which("sandbox-exec"), "there is a fence here")
class Unfenced(Agent):
    def test_without_a_fence_nothing_starts_by_itself(self):
        self.fence = ()
        self.assertIn("--no-fence", self.work(ok=False))
        self.assertFalse((self.notes / "asked").exists())


if __name__ == "__main__":
    unittest.main()
