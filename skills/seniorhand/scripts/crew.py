"""Many tasks for local agents, a few at a time. Each task is one Markdown file, each runs in a checkout of its own.

What is finished is read from git, not remembered: a task counts as accepted when somebody who reviewed it has committed the result on its
branch. So the queue can be stopped and started again at any moment, and a task that builds on another one never starts on unreviewed work."""
import datetime
import fnmatch
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

try:
    import fcntl
except ImportError:
    fcntl = None

SAID = {0: "to review", 2: "to review", 1: "failed", 3: "not trusted"}
EXAMPLE = """---
project: ../my-app
files: src/orders/*, tests/orders*
after:
branch: feat/order-limit
---
What is wrong or missing, and for whom.

1. The rule, with its exceptions and what happens to everybody else.
2. What has to go on working.
3. What would show that it works.
"""


def git(*command, cwd):
    done = subprocess.run(["git", *command], cwd=cwd, capture_output=True, text=True)
    return done.stdout.strip() if not done.returncode else ""


def listed(text):
    return [item.strip() for item in (text or "").split(",") if item.strip()]


class Task:
    def __init__(self, file, folder):
        self.name, self.folder, self.wrong = file.stem, folder, []
        found = re.match(r"---\n(.*?)\n---\n(.*)", file.read_text(encoding="utf-8"), re.S)
        head = dict(re.findall(r"^([\w-]+):[ \t]*(.*?)[ \t]*$", found.group(1), re.M)) if found else {}
        self.request = found.group(2).strip() if found else ""
        self.files, self.after, self.owner = listed(head.get("files")), listed(head.get("after")), re.findall(r"^owner:[ \t]*(.+?)[ \t]*$", found.group(1), re.M) if found else []
        self.branch, self.base, self.start = head.get("branch") or f"feat/{self.name}", head.get("base", ""), ""
        self.note, self.told = folder / "results" / f"{self.name}.json", folder / "results" / f"{self.name}.txt"
        if not found or not self.request:
            self.wrong.append("needs a head between two --- and a request below it")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", self.name):
            self.wrong.append("the file name may have small letters, numbers and hyphens only")
        for key in set(head) - {"project", "files", "after", "branch", "base", "owner"}:
            self.wrong.append(f"{key}: is not known")
        place = (folder / os.path.expanduser(head.get("project") or "?")).resolve()
        shared = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=place) if place.is_dir() else ""
        # The main checkout, also when the head names a linked one
        self.project = pathlib.Path(shared).parent if shared.endswith("/.git") else None
        if not self.project:
            self.wrong.append(f"project: {head.get('project') or 'is missing'}, there is no git checkout")
        self.root = self.project.parent / f"{self.project.name}--worktrees" / self.name if self.project else None

    def notes(self):
        return json.loads(self.note.read_text()) if self.note.exists() else {}

    def write(self, **facts):
        self.note.parent.mkdir(exist_ok=True)
        spare = self.note.with_suffix(".half")
        spare.write_text(json.dumps({**self.notes(), **facts}, indent=3) + "\n")
        os.replace(spare, self.note)

    def state(self):
        """accepted, to review, failed, not trusted, interrupted, running or waiting"""
        notes = self.notes()
        if not notes:
            return "waiting"
        if notes["state"] == "running":
            try:
                os.kill(notes["pid"], 0)
                return "running"
            except OSError:
                return "interrupted"
        if notes.get("accepted"):
            return "accepted"
        if git("rev-list", "--count", f"{notes['start']}..refs/heads/{self.branch}", cwd=self.project) not in ("", "0") and not (self.root.is_dir() and git("status", "--porcelain", cwd=self.root)):
            self.write(accepted=True)  # The branch may be gone once it is merged
            return "accepted"
        return notes["state"]


def overlap(one, other):
    """Whether two patterns can mean the same file. In doubt they do."""
    fixed = lambda pattern: re.split(r"[*?\[]", pattern)[0]
    if fixed(one) == one and fixed(other) == other:
        return one == other or one.startswith(other.rstrip("/") + "/") or other.startswith(one.rstrip("/") + "/")
    return fnmatch.fnmatch(one, other) or fnmatch.fnmatch(other, one) or fixed(one).startswith(fixed(other)) or fixed(other).startswith(fixed(one))


def load(folder, home):
    tasks = {file.stem: Task(file, folder) for file in sorted(folder.glob("*.md")) if file.stem.lower() != "readme"}
    def before(name):
        """Everything a task builds on, directly or not. In a ring that includes itself."""
        found, open_ones = set(), list(tasks[name].after)
        while open_ones:
            one = open_ones.pop()
            if one in tasks and one not in found:
                found.add(one)
                open_ones += tasks[one].after
        return found
    for task in tasks.values():
        task.wrong += [f"after: {name} is not a task here" for name in task.after if name not in tasks]
        if task.name in before(task.name):
            task.wrong.append("waits for itself")
        if not task.project:
            continue
        near = [name for name in task.after if name in tasks and tasks[name].project == task.project]
        last = [name for name in near if not any(name in before(other) for other in near if other != name)]
        if len(last) > 1:
            task.wrong.append(f"builds on {' and '.join(last)}, which do not build on each other. Bring them together on one branch and name it with base:, or put them in a row")
        elif last and (tasks[last[0]].state() != "accepted" or git("rev-parse", "--verify", "-q", f"refs/heads/{tasks[last[0]].branch}", cwd=task.project)):
            task.base = tasks[last[0]].branch
        elif not task.base:
            config = task.project / home / "project.json"
            task.base = (json.loads(config.read_text()).get("base") if config.exists() else "") or git("branch", "--show-current", cwd=task.project)
        waits = last and tasks[last[0]].state() != "accepted"
        task.start = git("rev-parse", "--verify", "-q", f"{task.base}^{{commit}}", cwd=task.project)
        if not waits and not task.notes():
            if not task.start:
                task.wrong.append(f"{task.base} is not known in {task.project}")
            elif not git("cat-file", "-t", f"{task.start}:{home}/lock.json", cwd=task.project):
                task.wrong.append(f"{home} is not committed on {task.base}. Merge the setup first, or name a branch that has it with base:")
            elif task.root.exists() or git("rev-parse", "--verify", "-q", f"refs/heads/{task.branch}", cwd=task.project):
                task.wrong.append(f"{task.branch} or {task.root} exists already and was not made here. Choose another name")
        for other in tasks.values():
            if other.name < task.name and other.project == task.project and other.name not in before(task.name) and task.name not in before(other.name):
                if other.branch == task.branch:
                    task.wrong.append(f"has the same branch as {other.name}")
                same = [one for one in task.files for two in other.files if overlap(one, two)]
                if same and not (task.state() == "accepted" and other.state() == "accepted"):
                    task.wrong.append(f"may change the same files as {other.name} ({', '.join(same[:3])}). Add after: {other.name}, or name the files more exactly")
    return tasks


def room():
    """How many at once: about 5 GB of memory and two processors for each, with its tests."""
    try:
        memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 2**30
    except (ValueError, OSError, AttributeError):
        memory = 8
    return max(1, min((os.cpu_count() or 2) // 2, memory // 5))


def end(job):
    """Stops a worker and everything it started. The checks of a project run in groups of their own, so the group alone is not enough."""
    children = {}
    for line in subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines():
        pid, parent = map(int, line.split())
        children.setdefault(parent, []).append(pid)
    family = [job.pid]
    for pid in family:
        family += children.get(pid, [])
    for how in (signal.SIGTERM, signal.SIGKILL):
        for pid in family:
            try:
                os.kill(pid, how)
            except (ProcessLookupError, PermissionError):
                pass
        try:
            job.wait(3)
        except subprocess.TimeoutExpired:
            pass


def show(tasks):
    for task in tasks.values():
        notes, state = task.notes(), task.state()
        print(f"  {task.name:28} {state:12}" + (f" after {', '.join(task.after)}" if state == "waiting" and task.after else "") + (f" {notes.get('minutes', 0):g} min" if notes.get("minutes") else ""))
        for line in task.wrong:
            print(f"     WRONG  {line}")
        if state == "waiting" and not task.files:
            print("     No files: named, so nobody can tell whether it collides with another task")
        if state in ("to review", "failed", "not trusted", "interrupted"):
            print(f"     {task.root}\n     {task.told}")


def run(options, home, work):
    """`work(task, text)` gives the command for one task. It ends with 0 or 2 when the checks passed, 1 when not, 3 when it cannot be trusted."""
    folder = pathlib.Path(options.folder).expanduser().resolve()
    if options.new:
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / f"{options.new}.md"
        if file.exists():
            sys.exit(f"{file} exists already")
        file.write_text(EXAMPLE)
        print(f"Fill in {file}")
        return
    if not folder.is_dir():
        sys.exit(f"{folder} is not there. Begin with --new NAME")
    tasks = load(folder, home)
    if not tasks:
        sys.exit(f"There is no task in {folder}. Begin with --new NAME")
    if not options.go and not options.again:
        show(tasks)
        ready = sum(task.state() == "waiting" for task in tasks.values())
        print(f"\nNothing was started. {ready} waiting, {options.jobs or room()} at once. Add --go to start.")
        sys.exit(1 if any(task.wrong for task in tasks.values()) else 0)
    if options.again and options.again not in tasks:
        sys.exit(f"{options.again} is not a task here")
    if options.again and tasks[options.again].state() not in ("to review", "failed", "not trusted", "interrupted"):
        sys.exit(f"{options.again} is {tasks[options.again].state()}, there is nothing to repeat")
    wrong = [] if options.again else [task for task in tasks.values() if task.wrong and task.state() != "accepted"]
    if wrong:
        show({task.name: task for task in wrong})
        sys.exit("\nNothing was started. Correct these first.")
    (folder / "results").mkdir(exist_ok=True)
    (folder / "results/.gitignore").write_text("*\n")
    guard = open(folder / "results/.lock", "w")
    if fcntl:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit("This queue is already running. Without --go you see how far it is.")
    crew, stop = {}, threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    def begin(task, text=None):
        if text is None:
            task.root.parent.mkdir(exist_ok=True)
            made = subprocess.run(["git", "worktree", "add", "--no-track", "-q", "-b", task.branch, str(task.root), task.start], cwd=task.project, capture_output=True, text=True)
            if made.returncode:
                task.write(state="failed", start=task.start, pid=0)
                task.told.write_text(made.stderr)
                print(f"{task.name}: no checkout, {made.stderr.strip()[:200]}", flush=True)
                return
        out = open(task.told, "a" if text else "w")
        # A group of its own, so that Ctrl-C reaches the queue first and the queue decides
        job = subprocess.Popen(work(task, text or task.request), stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
        out.close()
        task.write(state="running", start=task.notes().get("start") or task.start, pid=job.pid, branch=task.branch, root=str(task.root), begun=f"{datetime.datetime.now():%Y-%m-%d %H:%M}")
        crew[task.name] = (task, job, time.time())
        print(f"{datetime.datetime.now():%H:%M}  {task.name}: started", flush=True)

    if options.again:
        task = tasks[options.again]
        if not task.root.is_dir():
            sys.exit(f"{task.root} is gone. Give the task a new name")
        begin(task, options.why or "This task was interrupted or did not pass. Look at what is there (git status, the task record) before you do anything, and repeat nothing that has happened already. Then finish the request:\n\n" + task.request)
    limit = options.jobs or room()
    while not stop.is_set():
        if not options.again:
            for task in tasks.values():
                if len(crew) >= limit:
                    break
                if task.name in crew or task.state() != "waiting" or any(tasks[name].state() != "accepted" for name in task.after):
                    continue
                if shutil.disk_usage(task.project).free < 10 * 2**30:
                    print("Less than 10 GB are free on the disk. Nothing more is started.", flush=True)
                    limit = 0
                    break
                # What it builds on may have been accepted since the queue was read
                task.start = git("rev-parse", "--verify", "-q", f"{task.base}^{{commit}}", cwd=task.project)
                begin(task)
        if not crew:
            break
        stop.wait(1)
        for name, (task, job, since) in list(crew.items()):
            if job.poll() is not None:
                task.write(state=SAID.get(job.returncode, "failed"), minutes=round((time.time() - since) / 60, 1), code=job.returncode)
                del crew[name]
                print(f"{datetime.datetime.now():%H:%M}  {name}: {task.state()}", flush=True)
    for task, job, _ in crew.values():
        end(job)
        task.write(state="interrupted")
    print()
    show(tasks)
    states = [task.state() for task in tasks.values()]
    print("\nReview each result yourself: read the whole diff, then commit it on its branch. That is what accepts it, and what lets the next ones start: run this again."
          "\nNot right? --again NAME --why \"what is wrong\" sends it back. Nothing was committed, pushed or merged.")
    sys.exit(130 if stop.is_set() else 1 if set(states) & {"failed", "not trusted", "interrupted"} else 0)


def options_for(parser):
    parser.add_argument("folder"); parser.add_argument("--go", action="store_true"); parser.add_argument("--jobs", type=int)
    parser.add_argument("--new", metavar="NAME"); parser.add_argument("--again", metavar="NAME"); parser.add_argument("--why"); parser.add_argument("--minutes", type=float, default=30)
