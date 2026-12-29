"""The queue, with a stand-in for the worker that does what the request says."""
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

TOP = pathlib.Path(__file__).resolve().parent.parent
PLACE = next(file.parent for file in (TOP / "crew.py", TOP / "skills/seniorhand/scripts/crew.py") if file.exists())
# The request is a shell script here. What it ends with is the verdict of the checks
DRIVER = f"""import argparse, sys
sys.path.insert(0, {str(PLACE)!r})
import crew
parse = argparse.ArgumentParser(); crew.options_for(parse)
crew.run(parse.parse_args(), ".agents/x", lambda task, text: ["sh", "-c", "cd " + str(task.root) + " && " + text])
"""


class Crew(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="crew-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "driver.py").write_text(DRIVER)
        self.queue = self.tmp / "queue"
        self.queue.mkdir()
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.tmp), "GIT_CONFIG_GLOBAL": "/dev/null"}
        self.app = self.make("app")

    def git(self, root, *command):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *command], cwd=root, env=self.env, capture_output=True, text=True, check=True).stdout.strip()

    def make(self, name, setup=True):
        root = self.tmp / name
        (root / ".agents/x").mkdir(parents=True)
        if setup:
            (root / ".agents/x/lock.json").write_text("{}")
        (root / "a.txt").write_text("one\n")
        self.git(root, "init", "-q", "-b", "main"); self.git(root, "add", "-A"); self.git(root, "commit", "-qm", "x")
        return root

    def task(self, name, request, **head):
        (self.queue / f"{name}.md").write_text("---\n" + "".join(f"{key}: {value}\n" for key, value in {"project": "../app", "files": f"{name}.txt", **head}.items()) + f"---\n{request}\n")

    def run_it(self, *options, ok=True):
        done = subprocess.run([sys.executable, str(self.tmp / "driver.py"), str(self.queue), *options], env=self.env, capture_output=True, text=True, timeout=60)
        if ok is not None:
            self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def root(self, name, app="app"):
        return self.tmp / f"{app}--worktrees" / name

    def accept(self, name):
        self.git(self.root(name), "add", "-A"); self.git(self.root(name), "commit", "-qm", name)

    def test_a_preview_starts_nothing(self):
        self.task("one", "echo hi > one.txt")
        self.assertIn("Nothing was started. 1 waiting", self.run_it())
        self.assertFalse(self.root("one").exists())

    def test_tasks_run_at_the_same_time_and_the_main_checkout_stays(self):
        # Each waits for the other one. Only together can they end
        self.task("one", f"touch {self.tmp}/a; n=0; until [ -f {self.tmp}/b ]; do sleep 0.1; n=$((n+1)); [ $n -gt 100 ] && exit 1; done; echo hi > one.txt")
        self.task("two", f"touch {self.tmp}/b; n=0; until [ -f {self.tmp}/a ]; do sleep 0.1; n=$((n+1)); [ $n -gt 100 ] && exit 1; done; exit 2")
        told = self.run_it("--go", "--jobs", "2")
        self.assertEqual(told.count(": to review"), 2, told)
        self.assertEqual((self.root("one") / "one.txt").read_text(), "hi\n")
        self.assertEqual(self.git(self.app, "status", "--porcelain"), "")
        self.assertEqual(self.git(self.app, "log", "--oneline", "--all").count("\n"), 0)

    def test_no_more_than_allowed_at_once(self):
        for name in ("one", "two", "three", "four"):
            self.task(name, f"mkdir {self.tmp}/run-$$; ls -d {self.tmp}/run-* | wc -l >> {self.tmp}/count; sleep 0.4; rmdir {self.tmp}/run-$$")
        self.run_it("--go", "--jobs", "2")
        seen = [int(line) for line in (self.tmp / "count").read_text().split()]
        self.assertEqual(len(seen), 4)
        self.assertLessEqual(max(seen), 2)

    def test_what_builds_on_another_waits_for_the_review_and_gets_its_work(self):
        self.task("one", "echo hi > one.txt")
        self.task("two", "cat one.txt > two.txt", after="one")
        self.run_it("--go")
        self.assertFalse(self.root("two").exists())
        self.accept("one")
        told = self.run_it("--go")
        self.assertRegex(told, r"one +accepted")
        self.assertEqual((self.root("two") / "two.txt").read_text(), "hi\n")
        # Running it again repeats nothing
        self.assertNotIn("started", self.run_it("--go"))

    def test_a_merged_branch_that_is_gone_still_counts(self):
        self.task("one", "echo hi > one.txt")
        self.task("two", "cat one.txt > two.txt", after="one")
        self.run_it("--go"); self.accept("one"); self.run_it()
        self.git(self.app, "merge", "-q", "feat/one"); self.git(self.app, "worktree", "remove", str(self.root("one"))); self.git(self.app, "branch", "-D", "feat/one")
        self.run_it("--go")
        self.assertEqual((self.root("two") / "two.txt").read_text(), "hi\n")

    def test_a_failure_blocks_only_what_builds_on_it_and_can_go_back(self):
        self.task("one", "exit 1"); self.task("two", "true", after="one"); self.task("three", "echo x > three.txt")
        told = self.run_it("--go", ok=False)
        self.assertRegex(told, r"one +failed"); self.assertRegex(told, r"two +waiting"); self.assertRegex(told, r"three +to review")
        self.run_it("--again", "one", "--why", "echo better > one.txt", ok=None)
        self.assertEqual((self.root("one") / "one.txt").read_text(), "better\n")
        self.assertRegex(self.run_it(), r"one +to review")

    def test_a_result_that_cannot_be_trusted_is_named(self):
        self.task("one", "exit 3")
        self.assertRegex(self.run_it("--go", ok=False), r"one +not trusted")

    def test_mistakes_are_said_before_anything_starts(self):
        self.make("bare", setup=False)
        self.task("one", "true", files="src/*"); self.task("two", "true", files="src/orders.js")
        self.task("ring", "true", after="ring2"); self.task("ring2", "true", after="ring")
        self.task("lost", "true", project="../nowhere"); self.task("early", "true", project="../bare"); self.task("typo", "true", afer="one")
        told = self.run_it("--go", ok=False)
        for wanted in ("may change the same files as one", "waits for itself", "there is no git checkout", "is not committed on main", "afer: is not known", "Nothing was started"):
            self.assertIn(wanted, told)
        self.assertFalse((self.tmp / "app--worktrees").exists())

    def test_stopping_ends_the_workers_and_nothing_is_repeated_by_itself(self):
        (self.tmp / "deep.py").write_text(f"import subprocess\nrun = subprocess.Popen(['sleep', '60'], start_new_session=True)\nopen({str(self.tmp / 'deep')!r}, 'w').write(str(run.pid))\nrun.wait()\n")
        self.task("one", f"echo half > one.txt; echo $$ > {self.tmp}/pid; {sys.executable} {self.tmp}/deep.py")
        run = subprocess.Popen([sys.executable, str(self.tmp / "driver.py"), str(self.queue), "--go"], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for _ in range(100):
            if (self.tmp / "deep").exists() and (self.tmp / "deep").read_text():
                break
            time.sleep(0.1)
        self.assertIn("already running", self.run_it("--go", ok=False))
        run.send_signal(signal.SIGTERM)
        self.assertRegex(run.communicate(timeout=20)[0], r"one +interrupted")
        time.sleep(0.3)
        for name in ("pid", "deep"):
            with self.assertRaises(OSError):
                os.kill(int((self.tmp / name).read_text()), 0)
        self.run_it("--go", ok=False)
        self.assertEqual((self.root("one") / "one.txt").read_text(), "half\n")

    def test_a_queue_that_was_killed_shows_what_was_open(self):
        self.task("one", "true"); self.run_it("--go")
        note = self.queue / "results/one.json"
        note.write_text(json.dumps({**json.loads(note.read_text()), "state": "running", "pid": 99999999}))
        self.assertRegex(self.run_it(), r"one +interrupted")


if __name__ == "__main__":
    unittest.main()
