#!/usr/bin/env python3
"""Senior Hand for several projects: lessons that travel, who may decide about them, and work handed to small agents.
For the owner and the models the owner has named. It is never copied into a project. Python 3.9 or later, nothing to install.

  team.py init FOLDER [--senior claude:MODEL ...] [--model MODEL]   your own private repository for shared rules
  team.py add PATH                       a project that takes part. It needs .agents/seniorhand, see setup.py
  team.py whoami                         which model runs this session, from the runner's own record, and may it decide
  team.py lessons [ID]                   what waits for a decision, from all projects
  team.py lessons ID --accept H-01 | --reject | --defer | --local   --why "..."
  team.py release VERSION --notes "..."  the accepted rules become a version. No project changes by that
  team.py update PATH [--to VERSION] [--apply]   shows, then does it, uncommitted. Also the way back
  team.py halt VERSION --why "..."       stops a version and names the projects that have it
  team.py status                         projects, versions, waiting lessons, what the agents did

  team.py work PATH "<request>" --run --look     one agent inside a fence. Failed checks go back to it, a second one reads the result
  team.py look PATH "<request>"          only the reading
  team.py crew FOLDER [--go]             many tasks, one Markdown file each, a few at a time. --new NAME writes the first one
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "project")]
import crew
import seniorhand
import work as worker
from seniorhand import HOME, digest, git, lead, private, read_note, words, write_note

STATE = pathlib.Path(os.environ.get("SENIORHAND_STATE", "~/.local/state/seniorhand")).expanduser()
RUNNER = {"command": ["opencode", "run", "--standalone", "--auto", "--format", "json", "-m", "{model}", "{text}"], "resume": ["--session", "{session}"], "model": "", "keys": [], "login": ["opencode/auth.json"]}
NOSIGN = ("-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false")
TODAY = lambda: f"{datetime.date.today()}"


# ---------------------------------------------------------------------------------------------- this machine, your rules

def state():
    file = STATE / "state.json"
    return json.loads(file.read_text()) if file.exists() else {"house": None, "projects": {}}


def save_state(**facts):
    STATE.mkdir(parents=True, exist_ok=True)
    spare = STATE / f"state.{os.getpid()}"
    spare.write_text(json.dumps({**state(), **facts}, indent=3) + "\n")
    os.replace(spare, STATE / "state.json")


def house(needed=True):
    place = state()["house"]
    if place and (pathlib.Path(place) / "seniorhand.json").exists():
        return pathlib.Path(place)
    if needed:
        sys.exit(f"{place} is not there any more. If it moved: team.py init NEW-FOLDER" if place else "You have no repository for shared rules yet: team.py init FOLDER")
    return None


def config():
    place = house(needed=False)
    known = json.loads((place / "seniorhand.json").read_text()) if place else {}
    return {"seniors": known.get("seniors", {}), "runner": {**RUNNER, **known.get("runner", {})}}


def init(options):
    root = pathlib.Path(options.folder).expanduser().resolve()
    file = root / "seniorhand.json"
    if file.exists():
        save_state(house=str(root))
        print(f"Your shared rules are in {root} now.")
        return
    if root.exists() and any(root.iterdir()):
        sys.exit(f"{root} is not empty. Name a new folder.")
    seniors = {}
    for item in options.senior:
        runner, _, model = item.partition(":")
        if runner not in ("claude", "codex") or not model:
            sys.exit(f"{item}: say claude:MODEL or codex:MODEL with the exact id. Other runners keep no record that can be checked.")
        seniors.setdefault(runner, []).append(model)
    (root / "rules").mkdir(parents=True); (root / "lessons").mkdir()
    file.write_text(json.dumps({"seniors": seniors, "runner": {**RUNNER, "model": options.model or ""}}, indent=3) + "\n")
    (root / "releases.json").write_text("[]\n")
    (root / "README.md").write_text("# Our shared rules\n\nWhat one project learned and the others should know. Kept with Senior Hand, https://github.com/white-light-ai/seniorhand\n\nPrivate: keep this repository to yourself. It is never sent anywhere by the tool.\n")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    commit(root, "Begin our shared rules")
    save_state(house=str(root))
    print(f"Your shared rules live in {root}, a private git repository. Nothing sends it anywhere. Make a backup of it as you do for others.\n"
          f"May decide about rules: {', '.join(f'{model} in {runner}' for runner, models in seniors.items() for model in models) or 'only you, at a terminal'}\nNext: team.py add PATH for each project")


def commit(root, text):
    git("add", "-A", cwd=root)
    done = subprocess.run(["git", *NOSIGN, "commit", "-q", "-m", text], cwd=root, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"Git could not commit in {root}:\n{done.stdout}{done.stderr}")


# --------------------------------------------------------------------------------------------- who runs this session

def newest_model(file, find):
    """A session can change its model at any time, so only the newest one counts."""
    model = None
    with open(file, encoding="utf-8") as lines:
        for line in lines:
            try:
                model = find(json.loads(line)) or model
            except (ValueError, AttributeError, TypeError):
                continue
    return model


def identity(env=None, home=None):
    """Who answers in this session, from the runner's own record. What a model says about itself is never used."""
    env, home = dict(os.environ if env is None else env), pathlib.Path(home or pathlib.Path.home())
    no = lambda runner, why, model=None: {"runner": runner, "model": model, "senior": False, "why": why}
    if env.get("SENIORHAND_ROLE") == "worker":
        return no("worker", "started as a worker")
    if env.get("OPENCODE") or env.get("OPENCODE_SESSION_ID"):
        return no("opencode", "OpenCode keeps no record that can be checked here")
    found = []
    ident = env.get("CLAUDE_CODE_SESSION_ID", "")
    if re.fullmatch(r"[\w-]+", ident):
        files, address = list((home / ".claude/projects").glob(f"*/{ident}.jsonl")), env.get("ANTHROPIC_BASE_URL", "")
        model = newest_model(files[0], lambda event: (event.get("message") or {}).get("model") if event.get("type") == "assistant" and not event.get("isSidechain") else None) if files else None
        elsewhere = address and not re.match(r"https://api\.anthropic\.com/?$", address) or any(env.get(name) for name in ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"))
        found.append(("claude", model, "the answers come from another address, so the name proves nothing" if elsewhere else None))
    ident = env.get("CODEX_THREAD_ID") or env.get("CODEX_SESSION_ID") or ""
    if re.fullmatch(r"[\w-]+", ident):
        files, provider = sorted((home / ".codex/sessions").glob(f"*/*/*/*{ident}.jsonl")), []
        def find(event):
            body = event.get("payload") or {}
            if event.get("type") == "session_meta":
                provider.append(body.get("model_provider"))
            return body.get("model") if event.get("type") == "turn_context" else None
        model = newest_model(files[-1], find) if files else None
        why = None if provider and provider[-1] == "openai" else "the provider is not OpenAI itself"
        proxy = home / ".opencodex/config.json"
        if proxy.exists() and (json.loads(proxy.read_text()).get("codexMainAccountHardLockFallback") or {}).get("enabled"):
            why = "a local proxy may answer with another model"
        found.append(("codex", model, why))
    if len(found) != 1:
        return no("unclear" if found else "unknown", "two runners are nested, so it is not certain which one asks" if found else "no runner that keeps a record of its model was found")
    runner, model, why = found[0]
    model = re.sub(r"\[1m\]$", "", model or "") or None
    if not model:
        return no(runner, "this session has no record of its model")
    if why or model not in config()["seniors"].get(runner, []):
        return no(runner, why or f"{model} is not among the models the owner has named", model)
    return {"runner": runner, "model": model, "senior": True, "why": "named by the owner in seniorhand.json"}


def approver(action):
    who = identity()
    if who["senior"]:
        return f"{who['model']} in {who['runner']}, {TODAY()}"
    # Something only a person at a terminal does. It keeps an agent from approving by accident, it does not stop one that sets out to
    try:
        with open("/dev/tty", "r+") as terminal:
            terminal.write(f"{action}\nThis needs the owner ({who['why']}).\nType owner to go on: ")
            terminal.flush()
            if terminal.readline().strip() == "owner":
                return f"owner, {TODAY()}"
    except OSError:
        pass
    sys.exit(f"Not done: {action}\n{who['why']}. Only the owner at a terminal, or a model the owner has named, decides this.")


# --------------------------------------------------------------------------------------------------- projects and lessons

def project_of(path):
    root = seniorhand.root_of(path)
    if not (root / HOME / "project.json").exists():
        sys.exit(f"{root} has no {HOME} yet. First: python3 {HERE / 'setup.py'} {root}")
    return root


def add(options):
    root = project_of(options.path)
    shared = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)
    root = pathlib.Path(shared).parent if shared.endswith("/.git") else root
    name = json.loads((project_of(root) / HOME / "project.json").read_text())["name"]
    save_state(projects={**state()["projects"], str(root): name})
    print(f"{name} takes part.")


def waiting():
    for root, name in sorted(state()["projects"].items(), key=lambda pair: pair[1]):
        # A lesson is often written in a linked checkout, before it reaches the main one
        trees = [line[9:] for line in git("worktree", "list", "--porcelain", cwd=root).splitlines() if line.startswith("worktree ")] if os.path.isdir(root) else []
        seen = set()
        for tree in trees:
            for file in sorted((pathlib.Path(tree) / HOME / "proposals").glob("P-*.md")):
                head, body = read_note(file)
                if head.get("id") in seen:
                    continue
                seen.add(head.get("id"))
                place = house(needed=False)
                decided = place and (place / "lessons" / file.name).exists() and read_note(place / "lessons" / file.name)[0].get("status") not in ("proposed", "deferred")
                if head.get("status") in ("proposed", "deferred") and not decided:
                    yield file, head, body, name


def lessons(options):
    items = list(waiting())
    if not options.id:
        for file, head, body, origin in items:
            print(f"{head['id']}  {head['status']}  {'for all projects' if head.get('scope') == 'shared' else 'for its project'}  from {origin}, source {head.get('source')}\n   {re.search(r'^# (.*)$', body, re.M).group(1)}")
        print(f"\n{len(items)} waiting. team.py lessons ID shows one." if items else "Nothing is waiting.")
        return
    found = next((item for item in items if item[1]["id"] == options.id), None) or sys.exit(f"{options.id} is not waiting")
    file, head, body, origin = found
    action = "accepted" if options.accept else "deferred" if options.defer else "rejected" if options.reject else "kept in its project" if options.local else None
    root = house()
    if not action:
        print(f"{file}\n\n{body}\nBefore you accept it for all projects: try it on a case it must catch and on one it must leave alone, and write both into the file.\nThen write the rule in {root / 'rules'}, in the form of {HERE.parent / 'project/rules/W-01.md'}, with an id such as H-01,\n`families:` for the kinds of project it is about, and {head['id']} in `source:`.")
        for rule in [*sorted((root / "rules").glob("*.md")), *sorted((HERE.parent / "project/rules").glob("*.md"))]:
            other, _ = read_note(rule)
            if len(words(body) & words(other.get("title", "") + " " + other.get("triggers", ""))) >= 3:
                print(f"  about something similar: {other.get('id')}  {other.get('title')}")
        return
    if not options.why:
        sys.exit("Say why with --why")
    if options.accept:
        target = root / "rules" / f"{options.accept}.md"
        if head.get("scope") != "shared":
            sys.exit("This lesson is about one project. Keep it there with --local, or have it written again with --scope shared.")
        if private(body):
            sys.exit(f"It contains {', '.join(private(body))}. Remove that first.")
        if any("not known yet" in lead(body, title) or not lead(body, title) for title in ("Wrong when", "Must catch", "Must leave alone")):
            sys.exit(f"Fill in Wrong when, Must catch and Must leave alone in {file}, after trying both.")
        if not target.exists() or options.id not in target.read_text(encoding="utf-8"):
            sys.exit(f"Write the rule in {target} first, with {options.id} in its source: line.")
        wrong = problems([target])
        if wrong:
            sys.exit("\n".join(wrong))
    who = approver(f"{options.id}: {action}")
    head = {**head, "status": action, "decided": who, "reason": options.why}
    write_note(file, head, body)
    if head.get("scope") == "shared":
        write_note(root / "lessons" / file.name, head, body)
        commit(root, f"{options.id}: {action}\n\n{options.why}\n\nDecided by: {who}")
    print(f"{options.id} is {action} by {who}" + ("\nIt reaches the projects with: team.py release, then team.py update PATH" if options.accept else ""))


# ------------------------------------------------------------------------------------------------------------- versions

def problems(files=None):
    found = []
    for file in files or sorted((house() / "rules").glob("*.md")):
        head, body = read_note(file)
        missing = [key for key in ("id", "title", "status", "families", "triggers", "source") if not head.get(key)] + [title for title in ("Do", "Wrong when", "Check") if not lead(body, title)]
        if missing:
            found.append(f"{file.name} has no {', '.join(missing)}")
        if head.get("id") != file.stem or not re.fullmatch(r"H-\d{2,}", file.stem):
            found.append(f"{file.name}: the id and the name of the file are the same, and look like H-01")
        if private(file.read_text(encoding="utf-8")):
            found.append(f"{file.name} contains {', '.join(private(file.read_text(encoding='utf-8')))}")
        source = re.findall(r"P-[\w-]+", head.get("source", ""))
        if files is None and not any((house() / "lessons" / f"{name}.md").exists() and read_note(house() / "lessons" / f"{name}.md")[0].get("status") == "accepted" for name in source):
            found.append(f"{file.name}: no accepted lesson stands behind it. team.py lessons ID --accept {file.stem}")
    return found


def releases():
    return json.loads((house() / "releases.json").read_text())


def newest():
    return next((item["version"] for item in reversed(releases()) if item["status"] == "active"), None)


def hashed(files):
    return hashlib.sha256("".join(f"{name}\0{files[name]}\0" for name in sorted(files)).encode()).hexdigest()


def rules_of(version):
    """From the tag, never from the files as they are now. What was approved is what a project gets."""
    entry = next((item for item in releases() if item["version"] == version), None) or sys.exit(f"There is no version {version}")
    names = git("ls-tree", "--name-only", f"v{version}", "rules/", cwd=house()).splitlines()
    files = {pathlib.Path(name).name: subprocess.run(["git", "show", f"v{version}:{name}"], cwd=house(), capture_output=True).stdout.decode() for name in names}
    if hashed(files) != entry["hash"]:
        sys.exit(f"Version {version} is not what was approved. Nothing was installed. Compare the tag v{version} with releases.json.")
    return files


def release(options):
    if not re.fullmatch(r"\d+\.\d+\.\d+", options.version) or any(item["version"] == options.version for item in releases()):
        sys.exit("Use a new version such as 1.1.0")
    wrong = problems()
    if wrong:
        sys.exit("Not released:\n  " + "\n  ".join(wrong))
    who, root = approver(f"Release {options.version} of the shared rules"), house()
    files = {file.name: file.read_text(encoding="utf-8") for file in sorted((root / "rules").glob("*.md"))}
    (root / "releases.json").write_text(json.dumps([*releases(), {"version": options.version, "date": TODAY(), "status": "active", "approved": who, "hash": hashed(files), "notes": options.notes}], indent=3) + "\n")
    commit(root, f"Release {options.version}\n\n{options.notes}\n\nApproved by: {who}")
    subprocess.run(["git", *NOSIGN, "tag", "-a", f"v{options.version}", "-m", options.notes], cwd=root, check=True)
    print(f"Released {options.version}. No project has it yet:" + "".join(f"\n  team.py update {path}" for path in state()["projects"]))


def halt(options):
    items = releases()
    entry = next((item for item in items if item["version"] == options.version), None) or sys.exit(f"There is no version {options.version}")
    entry.update(status="halted", why=options.why, halted=approver(f"Halt {options.version}"))
    (house() / "releases.json").write_text(json.dumps(items, indent=3) + "\n")
    commit(house(), f"Halt {options.version}\n\n{options.why}")
    print(f"{options.version} is halted. The last good version is {newest() or 'none'}.")
    for root, name in state()["projects"].items():
        if pinned(root).get("version") == options.version:
            print(f"  {name} has it: team.py update {root} --to {newest() or 'none'} --apply")


def pinned(root):
    file = pathlib.Path(root) / HOME / "house.json"
    return json.loads(file.read_text()) if file.exists() else {}


def update(options):
    root = project_of(options.path)
    version = options.to or newest() or sys.exit("There is no version yet")
    home, old = root / HOME, pinned(root)
    if version != "none" and next((item["status"] for item in releases() if item["version"] == version), None) == "halted":
        sys.exit(f"{version} was halted. The last good version is {newest() or 'none'}.")
    families = {"any", *json.loads((home / "lock.json").read_text())["families"]}
    files = {}
    for name, text in (rules_of(version) if version != "none" else {}).items():
        head = dict(re.findall(r"^([\w-]+): *(.*)$", text.split("\n---\n")[0], re.M))
        if head.get("status") == "active" and families & set(re.split(r"\s*,\s*", head["families"])):
            files[f"house/{name}"] = text
    edited = [name for name, value in old.get("files", {}).items() if (home / name).exists() and digest((home / name).read_text(encoding="utf-8")) != value]
    if edited and not options.discard:
        sys.exit(f"Shared files were edited here: {', '.join(edited)}.\nMove what is worth keeping to {HOME}/local/ or {HOME}/exceptions/, then run this again with --discard. Nothing was changed.")
    todo = {name: text for name, text in files.items() if not (home / name).exists() or (home / name).read_text(encoding="utf-8") != text}
    gone = [name for name in old.get("files", {}) if name not in files and (home / name).exists()]
    for name in sorted({*todo, *gone}):
        print(f"  {'remove' if name in gone else 'change' if (home / name).exists() else 'add':8} {HOME}/{name}")
    for file in sorted((home / "exceptions").glob("*.md")):
        if f"house/{read_note(file)[0].get('rule')}.md" in todo:
            print(f"  look at  {file.relative_to(root)}, this project has an exception to it. It stays")
    if old.get("version") == version and not todo and not gone:
        print(f"{root.name} has {version} already.")
        return
    print(f"{root.name}: shared rules {old.get('version', 'none')} -> {version}" + ("" if files or version == "none" else ". None of them is about this kind of project"))
    if not options.apply:
        print("Nothing was changed. Add --apply to do it. The changes stay uncommitted.")
        return
    for name in gone:
        (home / name).unlink()
    for name, text in todo.items():
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text(text, encoding="utf-8")
    (home / "house.json").write_text(json.dumps({"version": version, "files": {name: digest(text) for name, text in sorted(files.items())}}, indent=3) + "\n")
    print(f"Done, uncommitted. The way back: team.py update {root} --to {old.get('version', 'none')} --apply")


def status(_options):
    place = house(needed=False)
    active = newest() if place else None
    print(f"Shared rules: {active or 'no version yet'}{f'  in {place}' if place else ''}")
    for item in releases() if place else []:
        if item["status"] == "halted":
            print(f"  {item['version']} HALTED: {item['why']}")
    print("\nPROJECTS on this computer")
    for root, name in sorted(state()["projects"].items(), key=lambda pair: pair[1]):
        if not (pathlib.Path(root) / HOME / "lock.json").exists():
            print(f"  {name:24} unknown, {HOME} is not in {root} now")
            continue
        has, kept = pinned(root), pathlib.Path(git("rev-parse", "--absolute-git-dir", cwd=root)) / "seniorhand-check"
        seen = json.loads(kept.read_text()) if kept.exists() else {}
        drift = [item for item, value in has.get("files", {}).items() if not (pathlib.Path(root) / HOME / item).exists() or digest((pathlib.Path(root) / HOME / item).read_text(encoding="utf-8")) != value]
        print(f"  {name:24} rules {has.get('version', 'none')}{f' (newer: {active}, not installed)' if active and has.get('version') != active else ''}  last check {seen.get('date', 'never')} {seen.get('result', '')}{'  EDITED ' + ', '.join(drift) if drift else ''}")
    file = STATE / "work.jsonl"
    runs = [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []
    if runs:
        good = sum(run["first"] != "fail" and not any(line.startswith("MUST") for line in run["read"] or []) for run in runs)
        print(f"\nAGENTS: {len(runs)} tasks, {sum(run['result'] in ('pass', 'review') for run in runs)} finished, {good} right the first time, {sorted(run['minutes'] for run in runs)[len(runs) // 2]:g} minutes in the middle")
        told = [f"{run['project']}: {line}" for run in runs[-20:] for line in run.get("slow") or []]
        print("".join(f"  slowed by  {line}\n" for line in told[-6:]), end="")
    items = list(waiting())
    print(f"\nLESSONS waiting: {len(items)}" + "".join(f"\n  {head['id']}  from {origin}" for _, head, _, origin in items))


# ------------------------------------------------------------------------------------------------------- handing out work

def hidden():
    place = house(needed=False)
    return [item for item in (place, HERE.parents[2] / "trials") if item and item.exists()]


def tidy_when_stopped():
    """Whoever is stopped by the queue still removes its temporary folder. The copy of the sign-in is in it."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))


def runner_of(options):
    runner = config()["runner"]
    runner["model"] = options.model or runner["model"] or sys.exit("Which model? Say --model, or put it into seniorhand.json under runner")
    return runner


def hand_out(options):
    tidy_when_stopped()
    worker.work(options, project_of(options.path), runner_of(options), STATE, hidden())


def look(options):
    tidy_when_stopped()
    root = project_of(options.path)
    task = seniorhand.Project(root).task()
    head = read_note(task)[0] if task else {}
    found, reader = worker.look(root, options.request, options.base or head.get("base", "HEAD"), runner_of(options), STATE, hidden(), options)
    print(reader.said if found is None else "\n".join(found) or "NOTHING")
    sys.exit(3 if found is None else 1 if any(line.startswith("MUST") for line in found) else 0)


def many(options):
    runner_of(options) if options.go or options.again else None
    def line(task, text):
        extra = [*(["--model", options.model] if options.model else []), *(["--no-fence"] if options.no_fence else []), *(["--docker"] if options.docker else [])]
        return [sys.executable, str(HERE / "team.py"), "work", str(task.root), text, "--run", "--look", "--minutes", str(options.minutes), *extra, *(part for words in task.owner for part in ("--owner", words))]
    crew.run(options, HOME, line)


def main():
    parse = argparse.ArgumentParser(prog="team.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parse.add_subparsers(dest="name", required=True)
    def command(name, run_it, *places):
        item = sub.add_parser(name)
        for place in places:
            item.add_argument(place.strip("?"), **({"nargs": "?"} if place.endswith("?") else {}))
        item.set_defaults(run_it=run_it)
        return item
    item = command("init", init, "folder"); item.add_argument("--senior", action="append", default=[], metavar="RUNNER:MODEL"); item.add_argument("--model")
    command("add", add, "path")
    command("whoami", lambda _: print(json.dumps(identity(), indent=3)))
    item = command("lessons", lessons, "id?"); item.add_argument("--accept", metavar="RULE"); item.add_argument("--why")
    for name in ("reject", "defer", "local"):
        item.add_argument(f"--{name}", action="store_true")
    command("release", release, "version").add_argument("--notes", required=True)
    command("halt", halt, "version").add_argument("--why", required=True)
    item = command("update", update, "path"); item.add_argument("--to"); item.add_argument("--apply", action="store_true"); item.add_argument("--discard", action="store_true")
    command("status", status)
    one = command("work", hand_out, "path", "request")
    one.add_argument("--run", action="store_true", help="also run the checks of the project"); one.add_argument("--look", action="store_true", help="a second agent reads the result")
    one.add_argument("--rounds", type=int, default=2, help="how often a failed check or a finding goes back"); one.add_argument("--owner", action="append", default=[], metavar="WORDS", help="what the owner said, word for word")
    two = command("look", look, "path", "request"); two.add_argument("--base")
    three = sub.add_parser("crew"); crew.options_for(three); three.set_defaults(run_it=many)
    for item in (one, two, three):
        item.add_argument("--model"); item.add_argument("--no-fence", action="store_true", help="where no fence exists, or none is wanted: the agent then has every right you have")
        item.add_argument("--docker", action="store_true", help="opens Docker to the agent. A container can write anywhere")
    for item in (one, two):
        item.add_argument("--minutes", type=float, default=30)
    options = parse.parse_args()
    options.run_it(options)


if __name__ == "__main__":
    main()
