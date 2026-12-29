"""Everything here runs in a temporary folder. Nothing on the machine is touched."""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
SKILL = REPO / "skills/seniorhand"


class World(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="seniorhand-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.tmp), "GIT_CONFIG_GLOBAL": "/dev/null", "PYTHONDONTWRITEBYTECODE": "1"}

    def git(self, root, *command):
        return subprocess.run(["git", *command], cwd=root, env=self.env, capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, root, text="x"):
        self.git(root, "add", "-A"); self.git(root, "commit", "-qm", text)

    def told(self, command, cwd, ok):
        done = subprocess.run([sys.executable, *map(str, command)], cwd=cwd, env=self.env, capture_output=True, text=True)
        if ok is not None:
            self.assertEqual(done.returncode == 0, ok, f"exit {done.returncode}\n{done.stdout}{done.stderr}")
        self.code = done.returncode
        return done.stdout + done.stderr

    def setup_in(self, root, *options, ok=True):
        return self.told([SKILL / "scripts/setup.py", root, *options], self.tmp, ok)

    def seniorhand(self, root, *command, ok=True):
        return self.told([".agents/seniorhand/seniorhand.py", *command], root, ok)

    def project(self, files=None, families="service", checks=None):
        root = self.tmp / "alpha"
        for path, text in {"README.md": "# alpha\n", "src/orders.js": "export const limit = 5\n", **(files or {})}.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        self.git(root, "init", "-q", "-b", "main")
        for key, value in (("user.name", "test"), ("user.email", "test@example.invalid"), ("commit.gpgsign", "false")):
            self.git(root, "config", key, value)
        self.commit(root)
        if families is not None:
            self.setup_in(root, "--families", families, "--apply")
            if checks:
                file = root / ".agents/seniorhand/project.json"
                file.write_text(json.dumps({**json.loads(file.read_text()), **checks}))
            self.commit(root)
        return root


class Setup(World):
    def test_preview_changes_nothing_and_own_text_stays(self):
        root = self.project({"AGENTS.md": "# Ours\n\nUse tabs.\n"}, families=None)
        self.assertIn("Nothing was changed", self.setup_in(root))
        self.assertEqual(self.git(root, "status", "--porcelain"), "")
        self.setup_in(root, "--apply")
        self.assertTrue((root / "AGENTS.md").read_text().startswith("# Ours\n\nUse tabs.\n"))
        self.commit(root)
        self.assertIn("nothing, everything is as it should be", self.setup_in(root, "--apply"))
        self.assertEqual(self.git(root, "status", "--porcelain"), "")

    def test_only_the_rules_that_apply(self):
        root = self.project({"thesis.tex": "x"}, families="")
        rules = {file.stem for file in (root / ".agents/seniorhand/rules").glob("*.md")}
        self.assertIn("W-01", rules); self.assertIn("C-01", rules)
        self.assertNotIn("U-01", rules); self.assertNotIn("D-01", rules)
        self.setup_in(root, "--families", "web-ui", "--apply")
        self.assertTrue((root / ".agents/seniorhand/measure.mjs").exists())
        self.setup_in(root, "--families", "", "--apply")
        self.assertFalse((root / ".agents/seniorhand/measure.mjs").exists())
        self.setup_in(root, "--families", "nonsense", ok=False)

    def test_edited_shared_files_are_not_overwritten(self):
        root = self.project()
        rule = root / ".agents/seniorhand/rules/W-01.md"
        rule.write_text(rule.read_text() + "\nMy own addition.\n")
        self.assertIn("were edited here", self.setup_in(root, "--apply", ok=False))
        self.assertIn("My own addition", rule.read_text())
        self.setup_in(root, "--apply", "--discard")
        self.assertNotIn("My own addition", rule.read_text())

    def test_generated_instructions_keep_our_section(self):
        root = self.project({".rules/main.md": "# Own rules\n", "AGENTS.md": "<!-- Source: .rules/main.md -->\n\n# Own rules\n\n<!-- Source: ../outside.md -->\n"})
        for name in ("AGENTS.md", ".rules/main.md"):
            self.assertIn("seniorhand:start", (root / name).read_text(), name)
        self.assertFalse((root.parent / "outside.md").exists())

    def test_what_cannot_work_is_said(self):
        (self.tmp / "plain").mkdir()
        self.assertIn("not a git repository", self.setup_in(self.tmp / "plain", ok=False))
        self.assertIn("not a git repository", self.setup_in(self.tmp / "nowhere", ok=False))
        self.git(self.tmp / "plain", "init", "-q")
        self.assertIn("no commit yet", self.setup_in(self.tmp / "plain", ok=False))
        root = self.project({".agents/craft/lock.json": "{}"}, families=None)
        self.assertIn("the earlier name", self.setup_in(root, "--apply", ok=False))
        self.assertFalse((root / ".agents/seniorhand").exists())
        shutil.rmtree(root)
        root = self.project({".gitignore": ".*/\n"}, families=None)
        self.assertIn("Git ignores .agents/seniorhand here", self.setup_in(root, "--apply"))


class Work(World):
    def finish(self, root):
        self.seniorhand(root, "note", "--when", "The limit is ten", "--files", "src/*")
        self.seniorhand(root, "decide", "--paths", "src/orders.js", "--choice", "Ten", "--why", "The request says so")
        self.seniorhand(root, "note", "--tick", "--checked", "read it")

    def test_the_whole_way(self):
        root = self.project()
        told = self.seniorhand(root, "start", "Raise the limit to ten")
        self.assertIn("Leave the other files in .agents/seniorhand unread", told)
        self.assertNotRegex(told, r"\bIST\b|@HOME@")
        self.assertIn("is not filled in", self.seniorhand(root, "check", ok=False))
        (root / "src/orders.js").write_text("export const limit = 10\n")
        self.assertIn("No decision says why this changed: src/orders.js", self.seniorhand(root, "check", ok=False))
        self.finish(root)
        self.assertIn("The record is complete", self.seniorhand(root, "check"))
        (root / "README.md").write_text("# better\n")
        self.assertIn("Changed, but not listed under Files: README.md", self.seniorhand(root, "check", ok=False))
        self.assertIn("Goal: Raise the limit to ten", self.seniorhand(root, "resume"))
        self.assertIn("The request says so", self.seniorhand(root, "why", "src/orders.js"))

    def test_the_right_rule_arrives(self):
        root = self.project()
        self.assertIn("W-01  An answer that never came", self.seniorhand(root, "start", "When the payment has a timeout people submit it twice"))

    def test_an_earlier_decision_comes_back_and_a_replaced_one_does_not(self):
        root = self.project()
        self.seniorhand(root, "start", "Raise the order limit")
        self.seniorhand(root, "decide", "--paths", "src/orders.js", "--choice", "Order limit is ten", "--why", "Warehouse limit")
        self.commit(root)
        told = self.seniorhand(root, "start", "Show the order limit on the first page")
        self.assertIn("Order limit is ten", told)
        ident = re.search(r"D-\S+-1(?= \|)", next((root / ".agents/seniorhand/tasks").glob("*raise*")).read_text()).group()
        self.seniorhand(root, "decide", "--paths", "src/orders.js", "--choice", "Order limit is twenty", "--why", "New warehouse", "--replaces", ident)
        told = self.seniorhand(root, "start", "Print the order limit in the report")
        self.assertIn("Order limit is twenty", told)
        self.assertNotIn("Order limit is ten", told)

    def test_the_owner_is_only_quoted_with_words(self):
        root = self.project()
        self.seniorhand(root, "start", "Raise the limit")
        self.assertIn("own words", self.seniorhand(root, "decide", "--paths", "x", "--choice", "a", "--why", "b", "--source", "owner", ok=False))

    def test_weaker_checks_and_leaks_are_shown(self):
        root = self.project({"src/orders.test.js": "test('a', () => { expect(1).toBe(1) })\n"})
        self.seniorhand(root, "start", "Raise the limit to ten")
        (root / "src/orders.test.js").write_text("test.skip('a', () => {})\n")
        (root / "src/orders.js").write_text("export const limit = 10\nconsole.log(JSON.stringify(user))\n")
        self.finish(root)
        told = self.seniorhand(root, "check", ok=False)
        for wanted in ("a test is skipped", "checks less than before", "whole records or secrets"):
            self.assertIn(wanted, told)

    def test_a_history_only_grows(self):
        root = self.project({"audit.log": "one\ntwo\n"}, checks={"history": ["audit.log"]})
        self.seniorhand(root, "start", "Clean the log")
        (root / "audit.log").write_text("one\ntwo\nthree\n")
        self.assertNotIn("earlier lines changed", self.seniorhand(root, "check", ok=False))
        (root / "audit.log").write_text("two\n")
        self.assertIn("earlier lines changed", self.seniorhand(root, "check", ok=False))

    def test_the_projects_checks_run_and_old_faults_are_not_blamed(self):
        root = self.project({"check.sh": "grep -q 'limit = 10' src/orders.js || { echo error: limit; exit 1; }\n", "old.sh": "echo error: always; exit 1\n"},
                            checks={"checks": {"limit": "sh check.sh", "old": "sh old.sh"}, "test": "echo ran {args}"})
        self.seniorhand(root, "start", "Raise the limit to ten")
        self.finish(root)
        (root / "src/orders.js").write_text("export const limit = 10\n")
        told = self.seniorhand(root, "check", "--run", ok=False)
        self.assertEqual(self.code, 2, told)
        self.assertIn("it failed in the same way before you started", told)
        self.assertIn("ran a.test.js", self.seniorhand(root, "test", "a.test.js"))

    def test_an_open_operation_blocks_the_end(self):
        root = self.project()
        self.seniorhand(root, "start", "Send the letters")
        self.seniorhand(root, "op", "send 40 letters", "--check", "count the outbox")
        self.assertIn("It is not known whether this happened", self.seniorhand(root, "check", ok=False))
        self.seniorhand(root, "op", "--done", "1")
        self.assertNotIn("It is not known whether this happened", self.seniorhand(root, "check", ok=False))

    def test_a_lesson_is_proposed_and_changes_nothing(self):
        root = self.project()
        self.seniorhand(root, "learn", "Round once at the end", "--cause", "each line was rounded", "--prevent", "a test with three lines")
        self.assertIn("status: proposed", next((root / ".agents/seniorhand/proposals").glob("*.md")).read_text())
        self.assertIn("must not contain an email address", self.seniorhand(root, "learn", "Ask anna@company.com", "--cause", "x", "--prevent", "y", "--scope", "shared", ok=False))

    def test_edited_shared_files_fail_the_check(self):
        root = self.project()
        self.seniorhand(root, "start", "Anything at all")
        (root / ".agents/seniorhand/guide.md").write_text("x")
        self.assertIn("Shared files were edited here: guide.md", self.seniorhand(root, "check", ok=False))

    def test_an_exception_and_a_local_rule_are_used(self):
        root = self.project()
        for name, text in {"exceptions/W-01.md": "---\nrule: W-01\nwhy: the bank refuses repeats itself\n---\n", "local/L-01.md": "---\nid: L-01\ntitle: Payments are in cents\nstatus: active\ntriggers: payment\n---\n**Do.** Use whole cents.\n"}.items():
            (root / ".agents/seniorhand" / name).parent.mkdir(exist_ok=True)
            (root / ".agents/seniorhand" / name).write_text(text)
        told = self.seniorhand(root, "start", "The payment has a timeout")
        self.assertIn("the bank refuses repeats itself", told)
        self.assertIn("Use whole cents", told)


class Package(unittest.TestCase):
    def test_one_version_everywhere(self):
        found = {json.loads((REPO / ".claude-plugin/plugin.json").read_text())["version"], re.search(r'^VERSION = "(.*)"', (SKILL / "scripts/setup.py").read_text(), re.M).group(1),
                 re.search(r'^  version: "(.*)"', (SKILL / "SKILL.md").read_text(), re.M).group(1)}
        self.assertEqual(len(found), 1, found)

    def test_links_lead_somewhere(self):
        for file in REPO.rglob("*.md"):
            for target in re.findall(r"\]\((?!https?:|#)([^)\s#]+)", file.read_text(encoding="utf-8")):
                self.assertTrue((file.parent / target).exists(), f"{file}: {target}")

    def test_the_text_only_plugin_has_the_same_rules(self):
        done = subprocess.run([sys.executable, "-B", REPO / "packaging/rules_only.py", "--check"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        overview = (REPO / "plugins/seniorhand-rules/skills/seniorhand-rules/SKILL.md").read_text()
        for file in (SKILL / "project/rules").glob("*.md"):
            self.assertIn(f"(references/{file.name})", overview)

    def test_the_text_only_plugin_is_only_text(self):
        """The directory takes programs only from verified organizations. This edition must not become one by accident, nor fetch one."""
        for file in (REPO / "plugins/seniorhand-rules").rglob("*"):
            if file.is_file() and file.name != ".DS_Store":
                self.assertTrue(file.suffix in {".md", ".json", ".png"} or file.name == "LICENSE", file)
                self.assertFalse(os.access(file, os.X_OK), file)
                if file.suffix == ".md":
                    self.assertIsNone(re.search(r"#!|\.(py|mjs|js|sh)\b|\b(curl|wget|npx|pip|python3?|node) ", file.read_text()), file)


if __name__ == "__main__":
    unittest.main()
