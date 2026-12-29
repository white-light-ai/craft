#!/usr/bin/env python3
"""seniorhand: shared engineering practice inside one project. Python 3.9 or later, nothing to install, works offline.

  seniorhand start "<the request>" [--paths GLOB ...]   rules, earlier decisions and other work that matter for this task
  seniorhand note --when "<how one can see it is done>" --files GLOB ...   before, then: seniorhand note --tick --checked "<command: result>"
  seniorhand decide --paths GLOB ... --choice "..." --why "..." [--source <rule id>|agent] [--words "what the owner said"] [--check "..."] [--replaces ID]
  seniorhand op "<what cannot be undone>" --check "<how to see whether it happened>"   before doing it, then: seniorhand op --done N
  seniorhand check [--run]                              compare the work with the task. --run also runs the project's own checks
  seniorhand test <file> ...                            only these tests, run the way the project runs them
  seniorhand tidy                                       the project's formatter writes the changed files
  seniorhand learn "<lesson>" --cause "..." --prevent "..." [--source owner|observed|guess] [--scope project|shared] [--revises ID]
  seniorhand why <word, path or id>                     decisions and rules about something, and what depends on it
  seniorhand resume                                     what was left open, compared with what is really there
  seniorhand measure <url> --save NAME | --against NAME   sizes, gaps and names on a page as text (web projects)

Installing and updating Senior Hand is not part of this file on purpose. That is setup.py of the skill, and the owner's decision.
"""
import argparse
import concurrent.futures
import contextlib
import datetime
try:
    import fcntl
except ImportError:  # Windows has none
    fcntl = None
import fnmatch
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import shlex
import signal
import subprocess
import sys
import tarfile
import tempfile

HOME = ".agents/seniorhand"
STOP = set("a an and are as at be but by can do does for from has have how i in into is it its me my not of on or our please so that the "
           "their them then there they this to up us was we were what when which while will with you your make made need needs should "
           "want page app fix add change update use new".split())


# ---------------------------------------------------------------------------------------------------------- small helpers

def git(*command, cwd=None, check=False):
    done = subprocess.run(["git", *command], cwd=cwd, capture_output=True, text=True)
    if check and done.returncode:
        sys.exit(f"git {' '.join(command)} failed: {done.stderr.strip()}")
    return done.stdout.rstrip("\n") if not done.returncode else ""


def root_of(folder="."):
    top = git("rev-parse", "--show-toplevel", cwd=folder)
    if not top:
        sys.exit("This is not a git repository. Go to the project first.")
    return pathlib.Path(top)


def words(text):
    """Lower case word stems, so that `duplicates`, `duplicated` and `duplicate` meet."""
    found = set()
    for word in re.findall(r"[a-z][a-z0-9]+", text.lower()):
        if word in STOP or len(word) < 3:
            continue
        for end in ("ications", "ication", "ations", "ation", "ings", "ing", "ies", "ied", "es", "ed", "s", "e", "y"):
            if word.endswith(end) and len(word) - len(end) >= 3:
                word = word[: -len(end)]
                break
        if len(word) > 4 and word[-1] == word[-2]:
            word = word[:-1]
        found.add(word)
    return found


def matches(path, globs):
    return any(fnmatch.fnmatch(path, glob) or fnmatch.fnmatch(path, glob.rstrip("/") + "/*") for glob in globs)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def read_note(file):
    """A markdown file with `key: value` lines between two `---`."""
    text = pathlib.Path(file).read_text(encoding="utf-8")
    head, body = {}, text
    if text.startswith("---\n") and "\n---\n" in text:
        top, body = text[4:].split("\n---\n", 1)
        for line in top.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                head[key.strip()] = value.strip()
    return head, body


def write_note(file, head, body):
    file = pathlib.Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("---\n" + "".join(f"{key}: {value}\n" for key, value in head.items()) + "---\n" + body, encoding="utf-8")


def section(body, title):
    found = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    return found.group(1).strip() if found else ""


def set_section(body, title, text):
    return re.sub(rf"(^## {re.escape(title)}\n)(.*?)(?=^## |\Z)", lambda found: found.group(1) + "\n" + text.strip() + "\n\n", body, flags=re.S | re.M)


class Project:
    def __init__(self, folder="."):
        self.root = root_of(folder)
        self.home = self.root / HOME
        file = self.home / "project.json"
        if not file.exists():
            sys.exit(f"{self.root} has not adopted seniorhand. Set it up with setup.py of the seniorhand skill, the owner decides that")
        self.config = json.loads(file.read_text())
        self.lock = json.loads((self.home / "lock.json").read_text())
        house = self.home / "house.json"
        self.house = json.loads(house.read_text()) if house.exists() else {"version": None, "files": {}}
        self.tasks = self.root / self.config.get("tasks", f"{HOME}/tasks")
        self.proposals = self.home / "proposals"

    def rules(self):
        """Pinned shared rules first, then those of the owner's other projects, then rules of this project, which win when they name the same thing."""
        for folder in (self.home / "rules", self.home / "house", self.home / "local"):
            for file in sorted(folder.glob("*.md")):
                head, body = read_note(file)
                # A file without an id was damaged. The check reports it, it must not stop the check
                if head.get("id") and head.get("status", "active") == "active":
                    yield {**head, "body": body.strip(), "file": file}

    def exceptions(self):
        return {head.get("rule"): head for head, _ in (read_note(file) for file in sorted((self.home / "exceptions").glob("*.md")))}

    def task(self, wanted=None):
        """The task of this branch and folder. `.git` keeps the pointer, so it is never committed or shared."""
        pointer = pathlib.Path(git("rev-parse", "--absolute-git-dir", cwd=self.root)) / "seniorhand-task"
        if wanted:
            pointer.write_text(str(wanted.relative_to(self.root)))
            return wanted
        if pointer.exists() and (self.root / pointer.read_text()).exists():
            return self.root / pointer.read_text()
        return None

    def decisions(self):
        """Every row of a table with an ID column, in task files and in the documents the project names."""
        files = list(self.tasks.glob("**/*.md"))
        for glob in self.config.get("decisions", []):
            files += self.root.glob(glob)
        for file in sorted(set(files)):
            titles, topic = None, ""
            lines = file.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines, 1):
                if line.startswith("#"):
                    topic = line.strip("# ")
                    titles = None
                elif line.startswith("|"):
                    cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
                    if titles is None:
                        titles = [cell.lower() for cell in cells]
                    elif not set("".join(cells)) <= set("-: "):
                        yield {**dict(zip(titles, cells)), "text": line, "topic": topic, "where": f"{file.relative_to(self.root)}:{number}"}
                elif line.startswith("- ") and file.parent != self.tasks:
                    rest = []
                    for more in lines[number:]:
                        if not re.match(r"\s+\S", more):
                            break
                        rest.append(more.strip())
                    yield {"text": " ".join([line, *rest]), "topic": topic, "where": f"{file.relative_to(self.root)}:{number}"}
                elif not line.strip():
                    titles = None

    def changed(self, base):
        names = git("diff", "--name-only", "--no-renames", base, cwd=self.root).splitlines()
        return sorted(set(names + git("ls-files", "--others", "--exclude-standard", cwd=self.root).splitlines()))

    def records(self, path):
        """Files that are the record itself. They need no decision of their own."""
        return path.startswith((f"{HOME}/tasks/", f"{HOME}/proposals/", str(self.tasks.relative_to(self.root)) + "/"))


def score(text, note):
    """How many different triggers of a rule or skill occur in the text. One phrase in the text counts twice."""
    found = words(text)
    points = 0
    for trigger in re.split(r"\s*,\s*", note.get("triggers", "")):
        if not trigger:
            continue
        parts = words(trigger)
        if parts and parts <= found:
            points += 2 if len(parts) > 1 else 1
    return points


def lead(body, title):
    found = re.search(rf"\*\*{title}\.?\*\*\s*(.*?)(?=\n\*\*|\Z)", body, re.S)
    return re.sub(r"\s+", " ", found.group(1)).strip() if found else ""


# -------------------------------------------------------------------------------------------------------------- commands

def chosen_rules(project, text, paths):
    picked = []
    skipped = project.exceptions()
    for rule in project.rules():
        points = score(text, rule)
        globs = [glob for glob in re.split(r"\s*,\s*", rule.get("paths", "")) if glob]
        if globs and any(matches(path, globs) for path in paths):
            points += 1
        if rule["id"] in skipped:
            rule["exception"] = skipped[rule["id"]].get("why", "see exceptions/")
        if points or rule.get("kind") == "constraint":
            picked.append((points, rule))
    picked.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    full = [rule for points, rule in picked if points][:4]
    return full, [rule for _, rule in picked if rule not in full and rule.get("kind") == "constraint"]


def skills(project, text):
    found = []
    for file in sorted(project.root.glob(".agents/skills/*/SKILL.md")):
        head, _ = read_note(file)
        points = len(words(text) & words(head.get("description", "") + " " + head.get("name", "")))
        if points:
            found.append((points, head.get("name"), str(file.relative_to(project.root))))
    return [item for item in sorted(found, reverse=True) if item[0] > 1][:3]


def relevant(project, text, paths, limit=6):
    wanted, rows = words(text), []
    for row in project.decisions():
        if re.search(r"\b(retired|replaced|rejected)\b", row.get("status", ""), re.I):
            continue
        points = len(wanted & words(row["text"] + " " + row["topic"]))
        if row.get("paths") and any(matches(path, [row["paths"].strip("`")]) for path in paths):
            points += 2
        if points > 1 or (points and row.get("id", "").startswith("D-")):
            rows.append((points, row))
    return [row for _, row in sorted(rows, key=lambda pair: -pair[0])[:limit]]


def elsewhere(project, paths):
    """Other checkouts of this repository with unfinished changes to the same files."""
    here, clashes = str(project.root), []
    if not paths:
        return clashes
    trees = [line[9:] for line in git("worktree", "list", "--porcelain", cwd=project.root).splitlines() if line.startswith("worktree ")]
    base = project.config.get("base", "main")
    jobs = [(tree, subprocess.Popen(["git", "status", "--porcelain", "--untracked-files=no"], cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True),
             subprocess.Popen(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
            for tree in trees if tree != here and os.path.isdir(tree)]
    for tree, dirty, ahead in jobs:
        try:
            names = [line[3:] for line in dirty.communicate(timeout=20)[0].splitlines()] + ahead.communicate(timeout=20)[0].splitlines()
        except subprocess.TimeoutExpired:
            dirty.kill(); ahead.kill()
            continue
        same = sorted({name for name in names if matches(name, paths)})
        if same:
            clashes.append((tree, same))
    return clashes


def beside(root, name):
    """A file or folder of another project, with content. An empty folder made by a tool is not a checkout (W-04). Linked checkouts live somewhere else than the
    main one, where the neighbour is, so both places are asked."""
    shared = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)
    for start in (pathlib.Path(root), *([pathlib.Path(shared).parent] if shared else [])):
        goal = start / os.path.expanduser(name)
        if goal.is_file() and goal.stat().st_size or goal.is_dir() and any(item for item in goal.iterdir() if item.name != ".git"):
            return goal.resolve()
    return None


def missing(project):
    for name, why in project.config.get("needs", {}).items():
        if not beside(project.root, name):
            yield f"{name}: {why}"


def start(options):
    project = Project()
    text = options.request
    mentioned = [name for name in re.findall(r"[\w./-]+\.\w+", text) if (project.root / name).exists()]
    paths = (options.paths or []) + mentioned
    now = datetime.datetime.now().astimezone()
    slug = "-".join(re.findall(r"[a-z0-9]+", text.lower())[:6])[:48].strip("-") or "task"
    file = project.tasks / f"{now:%Y-%m-%d}-{slug}.md"
    head = git("rev-parse", "HEAD", cwd=project.root)
    branch = git("branch", "--show-current", cwd=project.root) or "(no branch)"
    again = file.exists()
    if not again:
        write_note(file, {"id": f"T-{now:%Y%m%d}-{slug}", "started": f"{now:%Y-%m-%d %H:%M %z}", "base": head, "branch": branch, "status": "open"}, f"""# {text.strip().splitlines()[0][:100]}

## Goal

{text.strip()}

## Done when

- [ ] (what a person can see or a test can show, one line each)

## Not part of this

- (what you leave alone on purpose)

## Files

{chr(10).join('- ' + path for path in paths) or '- (one path or pattern each, for example src/pay/*)'}

## Decisions

| ID | Paths | Choice | Why | Source | Check | Status |
| --- | --- | --- | --- | --- | --- | --- |

## What was checked

- (command or measurement, and what it said. Also what nobody checked)

## Open

- Next: say when it is done and which files it needs
""")
    project.task(file)
    dirty = [line[3:] for line in git("status", "--porcelain", cwd=project.root).splitlines() if not project.records(line[3:].strip('"'))]
    print(f"seniorhand {project.lock['version']}  {project.config['name']}  {branch}  {head[:8]}  {project.root}")
    print(f"Task file: {file.relative_to(project.root)}{'  (continued)' if again else ''}")
    for line in missing(project):
        print(f"\nMISSING OR EMPTY  {line}\n  Do not guess what it says. Get it, or leave out the part that depends on it and say so (W-04).")
    for name, why in project.config.get("needs", {}).items():
        if beside(project.root, name):
            print(f"\nBESIDE IT  {beside(project.root, name)}: {why}")
    if dirty:
        print(f"\nAlready changed before you started, not by you: {', '.join(dirty[:8])}{' ...' if len(dirty) > 8 else ''}. Keep it.")
    for tree, same in elsewhere(project, paths)[:6]:
        print(f"\nAlso being changed in {tree}: {', '.join(same[:4])}. Do not copy or overwrite it. Tell the owner if both change the same lines.")
    full, brief = chosen_rules(project, text, paths)
    if full:
        print("\nRULES FOR THIS TASK")
    for rule in full:
        print(f"\n{rule['id']}  {rule['title']}")
        if rule.get("exception"):
            print(f"  This project has an exception: {rule['exception']}")
        for title in ("Do", "Wrong when", "Check"):
            if lead(rule["body"], title):
                print(f"  {title}: {lead(rule['body'], title)}")
    if brief:
        print("\nALWAYS")
        for rule in brief:
            print(f"  {rule['id']}  {rule['title']}")
    guides = [f"{HOME}/{name}" for name, letter in (("ui.md", "U"), ("design.md", "D")) if any(rule["id"].startswith(letter) for rule in full) and (project.home / name).exists()]
    if guides or skills(project, text):
        print("\nREAD FIRST, then follow the steps. Where they differ, the project's own comes before the shared one")
        for where in [*(where for _, _, where in skills(project, text)), *guides]:
            print(f"  {where}")
    rows = relevant(project, text, paths)
    if rows:
        print("\nDECIDED EARLIER, do not undo without the owner")
        for row in rows:
            print(f"  {row['where']}  {row.get('choice') or row.get('decision') or row['text'].strip('| -')}"[:260] + (f"  Because: {row.get('why') or row.get('reason')}"[:200] if row.get("why") or row.get("reason") else ""))
    print(f"""
NOW (this output, and what it names under READ FIRST, is all you need. Leave the other files in @HOME@ unread)
  1. seniorhand note --when "<what a person can see or a test can show>" --files <paths>
  2. Do what was asked and nothing else. What else you find goes into the record with seniorhand note --open "...", not into the code (W-05).
     After each choice: seniorhand decide --paths ... --choice "..." --why "..."
{chosen_tests(project)}  3. Read the request again. Does the person now have everything it asks for? A rule says how, it is never a reason to hand over less in silence.
     seniorhand note --tick --checked "<command: what it said>" --checked "<what nobody checked>"
  4. seniorhand check
  If the project folder, a disk or a tool disappears: stop and say so. Do not rebuild it, replace it or search the computer for it (W-04).
  If somebody corrects you: seniorhand learn""".replace("seniorhand ", f"{command()} ").replace("@HOME@", HOME))


def chosen_tests(project):
    return "     See it fail first, then pass: seniorhand test <test file>\n" if project.config.get("test") else ""


def command():
    """How this copy is called from the project's folder."""
    return "seniorhand" if os.environ.get("SENIORHAND_ON_PATH") else f"python3 {HOME}/seniorhand.py"


def need_task(project):
    file = project.task()
    if not file:
        sys.exit(f'No task has been started here. Run: {command()} start "<the request>"')
    return file


def decide(options):
    project = Project()
    file = need_task(project)
    head, body = read_note(file)
    if options.source.strip().lower() == "owner" and not options.words:
        sys.exit("A decision of the owner needs the owner's own words: --words \"...\". They did not say it? Then the choice is yours: leave --source out.")
    if options.words:
        options.source = f'owner: "{options.words}"'
    # Not the number of rows: a row that somebody took out would give its number to another decision
    number = max([int(found) for found in re.findall(r"^\| D-\S*?-(\d+) \|", body, re.M)], default=0) + 1
    ident = f"D-{head['id'][2:]}-{number}"
    clean = lambda text: re.sub(r"\s+", " ", (text or "").replace("|", "\\|")).strip()
    row = f"| {ident} | {', '.join(f'`{path.strip()}`' for given in options.paths for path in given.split(','))} | {clean(options.choice)} | {clean(options.why)} | {clean(options.source)} | {clean(options.check) or 'not checked yet'} | {options.status}{f', replaces {options.replaces}' if options.replaces else ''} |"
    rows = section(body, "Decisions")
    write_note(file, head, set_section(body, "Decisions", rows + "\n" + row))
    print(f"Recorded {ident}")
    if options.replaces:
        old = retire(project, options.replaces, ident)
        print(f"{options.replaces} {'is marked as replaced' if old else 'was not found as a row, check the id'}")
        report_belongings(project, options.replaces)


def retire(project, ident, by):
    for file in project.tasks.glob("**/*.md"):
        text = file.read_text(encoding="utf-8")
        changed = re.sub(rf"^(\| {re.escape(ident)} \|.*\| )[^|]*\|$", rf"\1replaced by {by} |", text, flags=re.M)
        if changed != text:
            file.write_text(changed, encoding="utf-8")
            return True
    return False


def belongings(project, ident):
    """Everything in the project that names an id: skills, documents, rules, tests and code."""
    found = git("grep", "-nIF", "--untracked", "-e", ident, "--", ".", cwd=project.root).splitlines()
    return [line for line in found if not project.records(line.split(":", 1)[0])]


def report_belongings(project, ident):
    lines = belongings(project, ident)
    if lines:
        print(f"These still name {ident}. The owner or a maintainer updates, replaces or removes them:")
        for line in lines[:20]:
            print("  " + line[:160])


def note(options):
    """Everything the record needs, without opening the file."""
    project = Project()
    file = need_task(project)
    head, body = read_note(file)
    for title, lines in (("Done when", [f"- [ ] {text}" for text in options.when or []]), ("Files", [f"- `{path.strip()}`" for given in options.files or [] for path in given.split(",")]),
                         ("Not part of this", [f"- {text}" for text in options.leave or []]), ("What was checked", [f"- {text}" for text in options.checked or []]), ("Open", [f"- {text}" for text in options.open or []])):
        if lines:
            there = [line for line in section(body, title).splitlines() if line.strip() and not re.match(r"- (?:\[ \] )?\(|- Next: say when", line)]
            body = set_section(body, title, "\n".join([*there, *(line for line in lines if line not in there)]))
    if options.tick:
        body = set_section(body, "Done when", re.sub(r"^- \[ \] (?!\()", "- [x] ", section(body, "Done when"), flags=re.M))
    write_note(file, head, body)
    print(f"Written to {file.relative_to(project.root)}")


def op(options):
    project = Project()
    file = need_task(project)
    head, body = read_note(file)
    text = section(body, "Open")
    if options.done:
        text, count = re.subn(rf"^- \[ \] op {options.done}:", f"- [x] op {options.done}:", text, flags=re.M)
        if not count:
            sys.exit(f"There is no open operation {options.done}")
        print(f"Operation {options.done} is done")
    else:
        if not options.what or not options.check:
            sys.exit('Say what you are about to do and how to see whether it happened: seniorhand op "send the 40 emails" --check "count lines in outbox"')
        number = len(re.findall(r"^- \[.\] op \d+:", text, re.M)) + 1
        text += f"\n- [ ] op {number}: {options.what}. To see whether it happened: {options.check}"
        print(f"Noted as operation {number}. Do it once. Then: {command()} op --done {number}")
    write_note(file, head, set_section(body, "Open", text))


def resume(_options):
    project = Project()
    file = need_task(project)
    head, body = read_note(file)
    print(f"{head['id']}  {head.get('status')}  {file.relative_to(project.root)}\n\nGoal: {section(body, 'Goal')}\n\nDone when:\n{section(body, 'Done when')}")
    branch = git("branch", "--show-current", cwd=project.root) or "(no branch)"
    if branch != head.get("branch"):
        print(f"\nThe task was started on {head.get('branch')}, this is {branch}. Find out why before you write anything.")
    if head["base"] != git("rev-parse", "HEAD", cwd=project.root):
        print(f"\nCommits since the start:\n{git('log', '--oneline', head['base'] + '..HEAD', cwd=project.root) or '  none, the start is not an ancestor. History was changed.'}")
    print("\nReally changed now:\n" + ("\n".join("  " + name for name in project.changed(head["base"]) if not project.records(name)) or "  nothing"))
    open_ops = re.findall(r"^- \[ \] (op .*)$", section(body, "Open"), re.M)
    if open_ops:
        print("\nMAY OR MAY NOT HAVE HAPPENED. Look first, repeat only if it did not. If you cannot tell and a repeat does harm, stop and ask.")
        print("\n".join("  " + line for line in open_ops))
    print(f"\nWhat was checked:\n{section(body, 'What was checked')}\n\nOpen:\n{section(body, 'Open')}")


PRIVATE = [("an email address", r"\b[\w.+-]+@(?!example\.|[\w-]+\.(?:invalid|local|example))[\w-]+\.\w+"),
           ("an IP address", r"\b(?!127\.0\.0\.1|0\.0\.0\.0)\d{1,3}(?:\.\d{1,3}){3}\b"),
           ("a phone number", r"(?<![\w-])\+?\d[\d ]{9,13}\d(?![\w-])"),
           ("a key or token", r"\b(?:sk-|ghp_|gho_|AKIA|xox[bp]-|eyJ)[\w-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY"),
           ("a path in a home folder", r"/(?:Users|home)/\w+")]


def private(text):
    return [name for name, pattern in PRIVATE if re.search(pattern, text)]


def learn(options):
    project = Project()
    text = " ".join(filter(None, [options.lesson, options.cause, options.prevent]))
    known = sorted(((len(words(options.lesson) & words(rule["title"] + " " + rule.get("triggers", "") + " " + lead(rule["body"], "Do"))), rule) for rule in project.rules()), key=lambda pair: -pair[0])
    now = datetime.datetime.now().astimezone()
    slug = "-".join(re.findall(r"[a-z0-9]+", options.lesson.lower())[:6])[:48]
    file = project.proposals / f"P-{now:%Y%m%d}-{slug}.md"
    leaks = private(text) + ([f"the name of this project ({project.config['name']})"] if options.scope == "shared" and project.config["name"].lower() in text.lower() else [])
    if options.scope == "shared" and leaks:
        sys.exit(f"A shared lesson must not contain {', '.join(leaks)}. Say it in general words and run this again.")
    if options.source == "guess" and options.scope == "shared" and not options.evidence:
        sys.exit("A guess needs --evidence before it is worth sharing. Record it with --scope project instead.")
    task = project.task()
    write_note(file, {"id": file.stem, "status": "proposed", "scope": options.scope, "source": options.source, "revises": options.revises or "-",
                      "task": read_note(task)[0]["id"] if task else "-", "project": project.config["name"] if options.scope == "project" else "-", "date": f"{now:%Y-%m-%d}"},
               f"""# {options.lesson}

**Cause.** {options.cause}

**Prevent.** {options.prevent}

**Evidence.** {options.evidence or 'the task named above'}

**Wrong when.** {options.limits or 'not known yet'}

**Must catch.** {options.applies or 'not known yet'}

**Must leave alone.** {options.leaves or 'not known yet'}
""")
    print(f"Proposed: {file.relative_to(project.root)}\nIt changes nothing until the owner or a maintainer accepts it. Finish your own task as usual.")
    if known and known[0][0] >= 3:
        print(f"{known[0][1]['id']} may cover this already: {known[0][1]['title']}. If it does, say so in the file: the rule was hard to find, which is a different problem.")
    if options.revises:
        report_belongings(project, options.revises)


def why(options):
    project = Project()
    wanted = words(options.about)
    exact = options.about.lower()
    shown = 0
    for rule in project.rules():
        if exact in (rule["id"].lower(), rule["title"].lower()) or score(options.about, rule):
            print(f"\n{rule['id']}  {rule['title']}\n{rule['body']}\n  from {rule['file'].relative_to(project.root)}")
            shown += 1
    for row in project.decisions():
        cell = row.get("paths", "").strip("`")
        if exact in row["text"].lower() or (cell and matches(options.about, [cell])) or (wanted and wanted <= words(row["text"] + " " + row["topic"])):
            print(f"\n{row['where']}  ({row['topic']})\n  {row['text'].strip('| ')}")
            shown += 1
    lines = belongings(project, options.about) if re.fullmatch(r"[A-Z]+-[\w-]+", options.about) else []
    if lines:
        print("\nDepends on it:")
        print("\n".join("  " + line[:160] for line in lines))
    if not shown and not lines:
        print("Nothing is recorded about this. git log -S may know more. If you decide something now, record it.")


# ----------------------------------------------------------------------------------------------------------------- check

WEAKER = [(r"^\+.*\b(?:it|test|describe)\.(?:skip|only|todo)\b|^\+.*@(?:pytest\.mark\.skip|unittest\.skip)", "a test is skipped or singled out"),
          (r"^\+.*\|\|\s*true\b|^\+.*continue-on-error:\s*true|^\+.*--no-verify", "a failure is hidden"),
          (r"^\+.*(?:biome-ignore|eslint-disable|@ts-ignore|@ts-nocheck|# type: ignore|# noqa)", "a check is switched off for a line")]
LEAKS = [(r"^\+.*\b(?:console\.\w+|log(?:ger)?(?:\.\w+)?|print)\(.*(?:JSON\.stringify|\.\.\.(?:user|member|person|body)|password|token|secret)", "a log line may write whole records or secrets")]
TESTS = ("test", "spec", "__tests__", "e2e", "fixtures", "snap", "baseline")


def links(project, files):
    """Relative links in markdown that lead nowhere, or to an empty file or folder."""
    for name in files:
        file = project.root / name
        if not name.endswith(".md") or not file.exists():
            continue
        for number, line in enumerate(file.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for target in re.findall(r"\]\((?!https?:|mailto:|#|/)([^)\s#]+)", line) + re.findall(r"`((?:\.\./)+[\w./-]+\.md)`", line):
                for start_at in ([file.parent] if f"]({target}" in line else [project.root, file.parent]):
                    goal = (start_at / target)
                    if goal.exists() and (goal.is_file() and goal.stat().st_size or goal.is_dir() and any(goal.iterdir())):
                        break
                else:
                    yield f"{name}:{number} leads to {target}, which is missing or empty"


def unseen_by_git(root):
    """A project that ignores every folder with a dot would never commit this one, while AGENTS.md sends everybody to it."""
    rule = git("check-ignore", "-v", "--no-index", f"{HOME}/lock.json", cwd=root).split("\t")[0]
    return f"Git ignores {HOME} here, because of {rule}. Nobody else would get it. Add the line !.agents/ below it" if rule and ":!" not in rule else ""


def check(options):
    project = Project()
    passed, failed, review, unseen = [], [], [], []
    file = project.task()
    if not file:
        failed.append(("No task was started, so there is nothing to compare the work with", f'{command()} start "<the request>"'))
        base, head, body = git("rev-parse", "HEAD", cwd=project.root), {}, ""
    else:
        head, body = read_note(file)
        base = head["base"]
        if not git("cat-file", "-t", base, cwd=project.root):
            failed.append((f"The start {base[:8]} is not in this repository", "check the branch, then start again"))
            base = "HEAD"
    changed = [name for name in project.changed(base) if not project.records(name)]
    lock = {**project.lock["files"], **project.house["files"]}
    drift = [name for name, value in lock.items() if not (project.home / name).exists() or digest((project.home / name).read_text(encoding="utf-8")) != value]
    # An update brings files exactly as they were released. That needs a maintainer, see below, and no reason for each file
    released = [] if drift else [f"{HOME}/{name}" for name in (*lock, "lock.json", "house.json", *([] if git("ls-tree", base, f"{HOME}/.gitignore", cwd=project.root) else [".gitignore"]))]
    own = [name for name in changed if name not in released]

    for title in ("Done when", "Files"):
        text = section(body, title)
        if file and (not text or re.search(r"^- (?:\[.\] )?\(", text, re.M)):
            failed.append((f'"{title}" is not filled in', f"write it in {file.relative_to(project.root)}"))
    left = re.findall(r"^- \[ \] (?!\()(.*)$", section(body, "Done when"), re.M)
    if left:
        failed.append((f"Not done yet: {'; '.join(left)[:200]}", "finish it and tick it, or say under Open why it stays"))
    if file and re.search(r"^- \(", section(body, "What was checked"), re.M):
        failed.append(('"What was checked" is not filled in', "write what you ran and what it said, and what nobody checked"))
    unsure = re.findall(r"^- \[ \] (op .*)$", section(body, "Open"), re.M)
    if unsure:
        failed.append((f"It is not known whether this happened: {'; '.join(unsure)[:200]}", f"look, then {command()} op --done N"))

    scope = [line.strip("- `").split(" ")[0].strip("`") for line in section(body, "Files").splitlines() if line.startswith("- ") and not line.startswith("- (")]
    outside = [name for name in own if scope and not matches(name, scope)]
    if outside:
        failed.append((f"Changed, but not listed under Files: {', '.join(outside[:6])}", "undo it if it does not belong to the task, or list it and say why in a decision"))

    rows = [row for row in project.decisions() if file and row["where"].startswith(str(file.relative_to(project.root)))]
    globs = [row["paths"].strip("` ") for row in rows if row.get("paths")]
    silent = [name for name in own if not matches(name, [part.strip(" `") for glob in globs for part in glob.split(",")])]
    if silent:
        failed.append((f"No decision says why this changed: {', '.join(silent[:6])}", f'{command()} decide --paths "{silent[0]}" --choice "..." --why "..."'))
    elif own:
        passed.append(f"{len(own)} changed files each have a decision")
    waiting = [row["id"] for row in rows if row.get("status") == "proposed"]
    if waiting:
        review.append((f"Proposed, not decided: {', '.join(waiting)}", "the owner decides. Until then do not publish it"))
    ids = {rule["id"] for rule in project.rules()}
    for row in rows:
        for cited in re.findall(r"\b[A-Z]{1,3}-\d{2}\b", row.get("source", "")):
            if cited not in ids:
                failed.append((f"{row.get('id')} cites {cited}, which is not an active rule here", f"{command()} why {cited}"))

    # What only the owner or a maintainer may change
    if drift:
        failed.append((f"Shared files were edited here: {', '.join(drift[:5])}", "git checkout them. A different rule for this project belongs in local/ or exceptions/, a better rule in seniorhand learn"))
    else:
        passed.append(f"Shared files are unchanged, version {project.lock['version']}")
    if unseen_by_git(project.root):
        failed.append((unseen_by_git(project.root), "git status then shows the folder"))
    guarded = [name for name in changed if matches(name, project.config.get("protected", [])) or name.startswith((f"{HOME}/local/", f"{HOME}/exceptions/", f"{HOME}/project.json", f"{HOME}/lock.json", f"{HOME}/house"))]
    if guarded:
        review.append((f"Needs the owner or a maintainer: {', '.join(guarded[:8])}", "say in the decision who asked for it"))

    diff = git("diff", "--no-renames", "-U0", base, cwd=project.root)
    for name in git("ls-files", "--others", "--exclude-standard", cwd=project.root).splitlines():
        target = project.root / name
        if target.is_file() and target.stat().st_size < 400_000 and not project.records(name):
            try:
                diff += f"\n+++ b/{name}\n" + "\n".join("+" + line for line in target.read_text(encoding="utf-8").splitlines())
            except (UnicodeDecodeError, PermissionError):
                pass
    current, lost, won = "", {}, {}
    for line in diff.splitlines():
        if line.startswith("+++ ") or line.startswith("--- "):
            if line[4:] != "/dev/null":
                current = line[6:]
            continue
        if project.records(current) or current.startswith(HOME + "/"):
            continue
        for pattern, meaning in WEAKER:
            # A document may speak about `|| true`, only a program can hide something with it
            if re.search(pattern, line) and not current.endswith(".md"):
                review.append((f"{current}: {meaning}: {line[1:].strip()[:90]}", "undo it, or have it approved with the reason"))
        for pattern, meaning in LEAKS:
            if re.search(pattern, line, re.I) and not any(part in current.lower() for part in TESTS):
                review.append((f"{current}: {meaning}: {line[1:].strip()[:90]}", "log the id, the outcome and the reason, without the values of the record (C-03)"))
        if any(part in current.lower() for part in TESTS) and re.search(r"\b(?:assert|expect|should)\b", line):
            (lost if line.startswith("-") else won)[current] = (lost if line.startswith("-") else won).get(current, 0) + 1
    for name, count in lost.items():
        if count > won.get(name, 0):
            review.append((f"{name} checks less than before: {count} checks removed, {won.get(name, 0)} added", "put them back, or have it approved"))
    for name in git("diff", "--name-only", "--diff-filter=D", "--no-renames", base, cwd=project.root).splitlines():
        if any(part in name.lower() for part in TESTS):
            review.append((f"A test file was removed: {name}", "put it back, or have it approved"))
    for name in changed:
        if matches(name, project.config.get("history", [])):
            try:
                now = (project.root / name).read_text(encoding="utf-8", errors="replace") if (project.root / name).exists() else ""
            except PermissionError:
                unseen.append(f"The earlier lines of {name}. This session may not read it")
                continue
            before = git("show", f"{base}:{name}", cwd=project.root)
            if before and not now.startswith(before.rstrip("\n")):
                failed.append((f"{name} is a history and earlier lines changed", f"git checkout {base[:8]} -- {name}. A correction is a new line (C-01)"))

    broken = list(links(project, [name for name in changed if name.endswith(".md")] + ["AGENTS.md"] + [str(path.relative_to(project.root)) for path in project.root.glob(".agents/skills/*/SKILL.md")]))
    fresh = [line for line in broken if line.split(":")[0] in changed]
    if fresh:
        failed.append((f"Links that lead nowhere: {'; '.join(fresh[:4])}", "correct the path"))
    old = [line for line in broken if line not in fresh]
    if old:
        review.append((f"Instructions that lead nowhere, not caused by you: {'; '.join(old[:4])}", "do not guess what they said. Tell the owner"))
    gone = {row["id"] for row in project.decisions() if row.get("id") and re.search(r"\breplaced by\b", row.get("status", ""))}
    stale = [line for ident in sorted(gone) for line in belongings(project, ident)]
    if stale:
        failed.append((f"Still names a replaced decision: {'; '.join(line[:90] for line in stale[:4])}", "the owner or a maintainer updates or removes it"))
    for tree, same in elsewhere(project, changed)[:4] if changed else []:
        review.append((f"{tree} also changes {', '.join(same[:3])}", "compare both before merging, keep both"))

    # {changed} stands for the changed files, so that old faults elsewhere are not laid at this task's door
    # Nor are our own files, which follow no project's style and are compared with the release instead
    there = [name for name in changed if (project.root / name).is_file() and not name.startswith(f"{HOME}/")]
    checks = {name: line_of(project, "check", name, there) for name, line in project.config.get("checks", {}).items() if there or "{changed}" not in line}
    about = {name: there if "{changed}" in project.config["checks"][name] else [] for name in checks}
    if options.run and checks:
        prepare(project)
        # Checks do not depend on each other, so nobody waits for them one by one
        with concurrent.futures.ThreadPoolExecutor(4) as crew:
            ended = dict(zip(checks, crew.map(lambda name: limited(project, "check", name, about[name]), checks)))
    for name, line in checks.items():
        if not options.run:
            unseen.append(f"{name}: {project.config['checks'][name]}  (check --run runs it)")
            continue
        done = ended[name]
        if done is None:
            # Says nothing about the work, so it is not a failure of it, and it is not a pass either
            review.append((f"{name} did not end in {limit(project)} minutes, so nobody knows: {line}", "is what it needs running? Look, do not restart what others use. Say that it was not checked"))
            continue
        if not done.returncode:
            passed.append(f"{name}: {line}")
            continue
        told = (done.stdout + done.stderr).strip()
        # A fault that was there before is not this task's. The same check on the untouched start says which lines are new
        before = limited(project, "check", name, about[name], base) if file else None
        new = [] if before is None or not before.returncode else fresh_faults(told, before.stdout + before.stderr)
        # A check that says nothing cannot be compared, so it counts against the task
        if before is not None and before.returncode and told and not new:
            review.append((f"{name} fails, and it failed in the same way before you started: {told[-500:]}", "leave it as it is, unless the request is about it. Say it under Open"))
        else:
            failed.append((f"{name} failed: {line}\n" + (("New since you started:\n" + "\n".join(new[:12])) if new else told[-900:]), f"{command()} tidy writes what the formatter can. Repair what is left" if project.config.get("tidy") and "{changed}" in project.config["checks"][name] else "fix the cause. Two attempts without new evidence: stop and hand over"))
    unseen.append("Whether the result is right for the person using it. No program here can tell")
    if project.config.get("families") and "web-ui" in project.config["families"] and any(name.endswith((".css", ".tsx", ".jsx", ".html", ".vue", ".svelte")) for name in changed):
        unseen.append("How it looks. Say what you measured, and that nobody looked, if nobody did (U-03)")

    review = list(dict.fromkeys(review))
    result = 1 if failed else 2 if review else 0
    # Kept beside the pointer to the task, so that one can see when somebody last looked
    kept = pathlib.Path(git("rev-parse", "--absolute-git-dir", cwd=project.root)) / "seniorhand-check"
    if os.access(kept.parent, os.W_OK):
        kept.write_text(json.dumps({"date": f"{datetime.datetime.now().astimezone():%Y-%m-%d %H:%M}", "result": ["passed", "failed", "needs review"][result], "head": git("rev-parse", "HEAD", cwd=project.root), "ran": bool(options.run)}))
        with open(kept.with_name("seniorhand-log"), "a") as log:
            log.write(json.dumps({"date": f"{datetime.datetime.now().astimezone():%Y-%m-%d}", "task": head.get("id", ""), "result": ["passed", "failed", "needs review"][result],
                                  "failed": [re.split(r"[:\n]", item[0])[0][:70] for item in failed]}) + "\n")
    if options.json:
        print(json.dumps({"result": ["pass", "fail", "review"][result], "passed": passed, "failed": failed, "review": review, "unseen": unseen}))
        sys.exit(result)
    for title, items in (("PASSED", passed), ("FAILED", failed), ("NEEDS THE OWNER OR A MAINTAINER", review), ("NOT CHECKED BY ANYBODY YET", unseen)):
        if items:
            print(f"\n{title}")
            for item in items:
                print(f"  {item}" if isinstance(item, str) else f"  {item[0]}\n     -> {item[1]}")
    print("\n" + ["The record is complete. That is not the same as the work being right.", "Not finished.", "Finished for you. Hand it over with this list, do not approve it yourself."][result])
    sys.exit(result)


@contextlib.contextmanager
def alone():
    """Agents call several commands at once. Each of these reads the task, changes it and writes it, so they take turns."""
    folder = git("rev-parse", "--absolute-git-dir")
    if not fcntl or not folder or not os.access(folder, os.W_OK):
        yield
        return
    with open(pathlib.Path(folder) / "seniorhand-lock", "w") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        yield


def limit(project):
    return project.config.get("minutes", 8)


def line_of(project, kind, name="", args=()):
    """A line of project.json with its places filled in. {changed} are the changed files, {args} what somebody wants to test."""
    line = project.config["checks"][name] if kind == "check" else project.config[kind]
    return line.replace("{changed}" if kind in ("check", "tidy") else "{args}", shlex.join(args))


def fresh_faults(now, before):
    """Lines that speak of a fault and were not there before. Numbers do not count: lines move and times differ."""
    def faults(text):
        lines = [re.sub(r"\x1b\[[0-9;]*m", "", line).strip() for line in text.splitlines()]
        named = [line for line in lines if re.search(r"error|fail|\u2717|\u00d7|warn|not found|cannot", line, re.I)]
        return {re.sub(r"\d+", "#", line): line for line in named or lines if line}
    old = faults(before)
    return [line for key, line in faults(now).items() if key not in old]


def limited(project, kind, name="", args=(), start=None):
    """Runs a line of project.json. None when it does not end: a service that hangs must not hang the agent as well.

    With `start` it runs on the files of that commit, in a folder of their own."""
    return at(project, start, lambda folder, known: ended_in_time(project, line_of(project, kind, name, known), folder=folder), args)


def at(project, start, run, args):
    if not start:
        return run(project.root, args)
    place = pathlib.Path(tempfile.mkdtemp(prefix="seniorhand-start-")).resolve()
    try:
        packed = subprocess.run(["git", "archive", "--format=tar", start], cwd=project.root, capture_output=True)
        if packed.returncode:
            return None
        with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as files:
            files.extractall(place, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        known = [name for name in args if (place / name).exists()]
        return run(place, known) if known or not args else subprocess.CompletedProcess("", 0, "", "")
    finally:
        # Docker can hold a mounted folder for a moment longer. An empty folder left behind is no reason to lose the answer
        shutil.rmtree(place, ignore_errors=True)


def ended_in_time(project, line, env=None, folder=None):
    run = subprocess.Popen(line, shell=True, env=env, cwd=folder or project.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out = run.communicate(timeout=limit(project) * 60)[0]
        return subprocess.CompletedProcess(line, run.returncode, out, "")
    except subprocess.TimeoutExpired:
        # Asked first, because a Docker client passes that on to its container. Forced after that
        for sent in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(run.pid, sent)
                run.communicate(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                # Already gone. macOS says "not permitted" for a group that has just ended
                continue
        return None


def prepare(project):
    """What the checks and the measuring need first, such as installed packages. Said once in project.json as `prepare`."""
    line = project.config.get("prepare")
    done = line and limited(project, "prepare")
    if line and done is None:
        sys.exit(f"Preparing did not end in {limit(project)} minutes, so nothing was checked. This says nothing about your change: {line}\nIs what it needs running? Look, do not restart what others use. Hand over and say that it was not checked.")
    if done and done.returncode:
        sys.exit(f"Preparing failed, so nothing was checked: {line}\n{(done.stdout + done.stderr).strip()[-900:]}")


def test(options):
    """The tests somebody names, run the way the project runs them. Everything at once is `seniorhand check --run`."""
    project = Project()
    if not project.config.get("test"):
        sys.exit("project.json does not say how to run a chosen test. seniorhand check --run runs all checks.")
    prepare(project)
    done = limited(project, "test", args=options.what)
    if done is None:
        sys.exit(f"Did not end in {limit(project)} minutes. That is not a failed test, nobody knows.")
    out = done.stdout.strip()
    print(out if len(out) < 9000 else f"{out[:2500]}\n[...]\n{out[-6000:]}")
    sys.exit(done.returncode)


def tidy(options):
    """Lets the formatter of the project write the changed files, so that nobody copies its output by hand."""
    project = Project()
    if not project.config.get("tidy"):
        sys.exit("project.json does not say how to format the changed files.")
    base = read_note(project.task())[0]["base"] if project.task() else "HEAD"
    names = [name for name in project.changed(base) if (project.root / name).is_file() and not name.startswith(f"{HOME}/")]
    if not names:
        sys.exit("Nothing has changed yet.")
    before = {name: digest((project.root / name).read_bytes().decode("utf-8", "replace")) for name in names}
    prepare(project)
    done = limited(project, "tidy", args=names)
    written = [name for name in names if (project.root / name).is_file() and digest((project.root / name).read_bytes().decode("utf-8", "replace")) != before[name]]
    print(f"Formatted: {', '.join(written)}" if written else "The format was right already.")
    if done is None or done.returncode:
        print(f"Left for you:\n{(done.stdout + done.stderr).strip()[-6000:] if done else 'it did not end in time'}")
        sys.exit(1)


def measure(options):
    project = Project()
    tool = project.home / "measure.mjs"
    if not tool.exists():
        sys.exit("This project did not adopt the web-ui family, so there is no measuring tool.")
    runner = project.config.get("measure", "node {tool} {args}")
    args = shlex.join([options.url, *(["--save", options.save] if options.save else []), *(["--against", options.against] if options.against else []), *(options.rest or [])])
    prepare(project)
    sys.exit(subprocess.run(runner.format(tool=f"{HOME}/measure.mjs", args=args), shell=True, cwd=project.root).returncode)


def main(arguments=None):
    parse = argparse.ArgumentParser(prog="seniorhand", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parse.add_subparsers(dest="name", required=True)
    item = sub.add_parser("start"); item.add_argument("request"); item.add_argument("--paths", nargs="*", action="extend"); item.set_defaults(run_it=start)
    item = sub.add_parser("decide"); item.set_defaults(run_it=decide)
    item.add_argument("--paths", required=True, nargs="+", action="extend")
    for name in ("choice", "why"):
        item.add_argument(f"--{name}", required=True)
    item.add_argument("--status", choices=["active", "proposed"], default="active", help="proposed: the owner has not decided yet")
    item.add_argument("--source", default="agent"); item.add_argument("--words", help="what the owner said, word for word"); item.add_argument("--check"); item.add_argument("--replaces")
    item = sub.add_parser("note"); item.add_argument("--files", nargs="+", action="extend"); item.add_argument("--tick", action="store_true", help="everything under Done when is true now"); item.set_defaults(run_it=note)
    for name in ("when", "leave", "checked", "open"):
        item.add_argument(f"--{name}", action="append")
    item = sub.add_parser("op"); item.add_argument("what", nargs="?"); item.add_argument("--check"); item.add_argument("--done", type=int); item.set_defaults(run_it=op)
    item = sub.add_parser("check"); item.add_argument("--run", action="store_true"); item.add_argument("--json", action="store_true"); item.set_defaults(run_it=check)
    sub.add_parser("tidy").set_defaults(run_it=tidy)
    item = sub.add_parser("test"); item.add_argument("what", nargs="+", help="files, or whatever the test runner of the project takes"); item.set_defaults(run_it=test)
    item = sub.add_parser("learn"); item.add_argument("lesson"); item.set_defaults(run_it=learn)
    item.add_argument("--cause", required=True); item.add_argument("--prevent", required=True)
    item.add_argument("--source", choices=["owner", "observed", "guess"], default="observed"); item.add_argument("--scope", choices=["project", "shared"], default="project")
    for name in ("evidence", "limits", "applies", "leaves", "revises"):
        item.add_argument(f"--{name}")
    item = sub.add_parser("why"); item.add_argument("about"); item.set_defaults(run_it=why)
    item = sub.add_parser("resume"); item.set_defaults(run_it=resume)
    item = sub.add_parser("measure"); item.add_argument("url"); item.add_argument("--save"); item.add_argument("--against"); item.add_argument("rest", nargs=argparse.REMAINDER); item.set_defaults(run_it=measure)
    options = parse.parse_args(arguments)
    if options.run_it in (decide, note, op):
        with alone():
            return options.run_it(options)
    options.run_it(options)


if __name__ == "__main__":
    main()
