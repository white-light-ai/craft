#!/usr/bin/env python3
"""Puts Senior Hand into a git project, or updates it. Python 3.9 or later, nothing to install, works offline.

  python3 setup.py PATH                               shows what would change and changes nothing
  python3 setup.py PATH --apply                       does it. The changes stay uncommitted, so git shows and undoes them
  python3 setup.py PATH --families web-ui,service     which extra rules. Left out: guessed from the files, or as before
  python3 setup.py PATH --apply --discard             also overwrites shared files that were edited in the project

It writes only .agents/seniorhand and one marked section in AGENTS.md. It sends nothing anywhere.
"""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

VERSION = "2.1.0"
SOURCE = pathlib.Path(__file__).resolve().parent.parent / "project"
HOME = ".agents/seniorhand"
FAMILIES = ("service", "web-ui")
MARK = ("<!-- seniorhand:start, written by the seniorhand skill, do not edit by hand -->", "<!-- seniorhand:end -->")
SECTION = """## Shared engineering practice (Senior Hand)

For every task that changes something:

1. `python3 .agents/seniorhand/seniorhand.py start "<the request>"`: rules, skills and earlier decisions that matter for this task.
2. Do what was asked and nothing else. After each choice: `python3 .agents/seniorhand/seniorhand.py decide --paths ... --choice ... --why ...`
   What else you find is reported, not fixed: `... seniorhand.py note --open "..."`
3. `python3 .agents/seniorhand/seniorhand.py check` before you say it is done.

New here or stuck: `.agents/seniorhand/guide.md`. When somebody corrects you: `... seniorhand.py learn`. Rules, skills and shared files are changed only by the owner or a maintainer the owner has named. Everybody else proposes."""


def git(*command, cwd):
    done = subprocess.run(["git", *command], cwd=cwd, capture_output=True, text=True)
    return done.stdout.strip() if not done.returncode else ""


def digest(text):
    """The same as in seniorhand.py, which compares with it."""
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def guess(root):
    names = git("ls-files", cwd=root).splitlines()
    found = set()
    if any(name.endswith((".tsx", ".jsx", ".vue", ".svelte", ".css", ".html")) for name in names):
        found.add("web-ui")
    if any(re.search(r"(^|/)(routes?|api|server|handlers?|migrations?|cron|jobs?)(/|\.)", name) for name in names):
        found.add("service")
    return sorted(found)


def selected(families):
    """What this project gets: the tool, the guide, the rules that apply and the extras of its families."""
    wanted, out = {"any", *families}, {}
    for name in ("seniorhand.py", "guide.md", "design.md"):
        out[name] = (SOURCE / name).read_text(encoding="utf-8")
    for file in sorted((SOURCE / "rules").glob("*.md")):
        text = file.read_text(encoding="utf-8")
        given = re.search(r"^families: *(.*)$", text, re.M)
        if wanted & set(re.split(r"\s*,\s*", given.group(1) if given else "any")):
            out[f"rules/{file.name}"] = text
    for family in families:
        for file in sorted((SOURCE / "families" / family).rglob("*")):
            if file.is_file():
                out[file.relative_to(SOURCE / "families" / family).as_posix()] = file.read_text(encoding="utf-8")
    return out


def with_section(text):
    """Puts our few lines into a file that belongs to somebody else, and touches nothing else in it."""
    block = f"{MARK[0]}\n{SECTION}\n{MARK[1]}"
    if MARK[0] in text and MARK[1] in text.split(MARK[0], 1)[1]:
        head, rest = text.split(MARK[0], 1)
        return head + block + rest.split(MARK[1], 1)[1]
    return (text.rstrip("\n") + "\n\n" if text.strip() else "") + block + "\n"


def made_from(root):
    """Some projects generate AGENTS.md. Our section has to be in the source as well, or it is gone the next time."""
    entry = root / "AGENTS.md"
    named = re.findall(r"^<!-- Source: (\S+) -->$", entry.read_text(encoding="utf-8"), re.M) if entry.exists() else []
    return [name for name in named if name != "AGENTS.md" and root in (root / name).resolve().parents and (root / name).is_file()][:1]


def name_of(root):
    """A linked checkout has a folder name of its own, the project keeps its name."""
    shared = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)
    return pathlib.Path(shared).parent.name if shared.endswith("/.git") else root.name


def plan(root, families, old):
    home, files, todo = root / HOME, selected(families), {}

    def put(path, text):
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            todo[path.relative_to(root).as_posix()] = ("change" if path.exists() else "add", text)

    for name, text in files.items():
        put(home / name, text)
    for name in old.get("files", {}):
        if name not in files and (home / name).exists():
            todo[f"{HOME}/{name}"] = ("remove", None)
    put(home / "lock.json", json.dumps({"version": VERSION, "families": families, "files": {name: digest(text) for name, text in sorted(files.items())}}, indent=3) + "\n")
    put(home / ".gitignore", "# What a page looked like on this machine. It can hold names, so it is never committed\nmeasures/\n")
    if not (home / "project.json").exists():
        base = next((name for name in ("main", "master", "dev") if git("rev-parse", "--verify", "-q", name, cwd=root)), git("branch", "--show-current", cwd=root) or "main")
        put(home / "project.json", json.dumps({"name": name_of(root), "families": families, "base": base, "protected": ["AGENTS.md", "CLAUDE.md", ".agents/skills/*", ".github/*", ".husky/*"],
                                               "decisions": [], "history": [], "checks": {}}, indent=3) + "\n")
    for name in ("AGENTS.md", *made_from(root)):
        entry = root / name
        put(entry, with_section(entry.read_text(encoding="utf-8") if entry.exists() else ""))
    return todo


def main():
    parse = argparse.ArgumentParser(prog="setup.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parse.add_argument("path", nargs="?", default="."); parse.add_argument("--families")
    parse.add_argument("--apply", action="store_true"); parse.add_argument("--discard", action="store_true")
    options = parse.parse_args()
    top = git("rev-parse", "--show-toplevel", cwd=options.path) if pathlib.Path(options.path).is_dir() else ""
    if not top:
        sys.exit(f"{options.path} is not a git repository. Senior Hand needs git, to compare the work with where it started.")
    root = pathlib.Path(top).resolve()
    if not git("rev-parse", "--verify", "-q", "HEAD", cwd=root):
        sys.exit("This repository has no commit yet. Make the first one, then run this again.")
    if (root / ".agents/craft").exists():
        sys.exit("This project has .agents/craft, the earlier name of this tool. Two copies would keep two records. Move it first, the end of the README says how. Nothing was changed.")
    lock = root / HOME / "lock.json"
    old = json.loads(lock.read_text(encoding="utf-8")) if lock.exists() else {}
    families = sorted({name.strip() for name in options.families.split(",") if name.strip()}) if options.families is not None else old.get("families", guess(root))
    wrong = set(families) - set(FAMILIES)
    if wrong:
        sys.exit(f"Unknown family {', '.join(sorted(wrong))}. Known: {', '.join(FAMILIES)}")
    print(f"{name_of(root)}: seniorhand {VERSION}{' (now ' + old['version'] + ')' if old else ''}, families: {', '.join(families) or 'none, only the general rules'}")
    edited = [name for name, value in old.get("files", {}).items() if (root / HOME / name).exists() and digest((root / HOME / name).read_text(encoding="utf-8")) != value]
    if edited and not options.discard:
        sys.exit(f"\nShared files were edited here: {', '.join(edited)}.\nMove what is worth keeping to {HOME}/local/ or {HOME}/exceptions/, then run this again with --discard. Nothing was changed.")
    todo = plan(root, families, old)
    for name, (kind, _) in sorted(todo.items()):
        print(f"  {kind:8} {name}")
    if not todo:
        print("  nothing, everything is as it should be")
    elif not options.apply:
        print("\nNothing was changed. Add --apply to do it. The changes stay uncommitted, so git shows and undoes them.")
        return
    for name, (kind, text) in todo.items():
        file = root / name
        if kind == "remove":
            file.unlink()
        else:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text, encoding="utf-8")
    ignored = git("check-ignore", "-v", "--no-index", f"{HOME}/lock.json", cwd=root).split("\t")[0]
    if ignored and ":!" not in ignored:
        print(f"\nGit ignores {HOME} here, because of {ignored}. Nobody else would get it. Add the line !.agents/ below it.")
    if not json.loads((root / HOME / "project.json").read_text(encoding="utf-8")).get("checks"):
        print(f"\nNEXT: {HOME}/project.json does not say yet how this project is checked. Follow {SOURCE.parent / 'references/project-setup.md'}")
    if todo:
        print("\nDone, uncommitted. Look at it with git status and git diff.")


if __name__ == "__main__":
    main()
