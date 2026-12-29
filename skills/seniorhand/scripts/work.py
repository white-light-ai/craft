"""One small agent inside a fence. Imported by team.py, never copied into a project.

It writes into its checkout and nowhere else, and sees no keys, no other projects and no connected services. The start and the checks belong
to the launcher. What fails goes back to the same agent, and a second one that knows nothing of the first reads the result.
The fence is the sandbox of macOS. Elsewhere there is none, and then nothing starts without --no-fence."""
import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

import seniorhand
from seniorhand import HOME, digest, git, read_note, write_note

USER = pathlib.Path.home()
# What people and tools keep in a home folder that no task in a project needs
PRIVATE = [".ssh", ".aws", ".gnupg", ".azure", ".kube", ".docker/config.json", ".config/gh", ".config/gcloud", ".git-credentials", ".netrc", ".codex", ".claude/projects", ".claude.json", ".opencodex",
           ".mcp-auth", ".bash_history", ".zsh_history", ".python_history", ".local/state/seniorhand", "Documents", "Desktop", "Downloads", "Pictures", "Movies", "Library/Keychains", "Library/Messages",
           "Library/Mail", "Library/Safari", "Library/Cookies", "Library/Containers", "Library/Group Containers", "Library/Mobile Documents"]
# Files that git ignores on purpose. In a folder somebody works in, they are keys and copies of real data
SECRET = re.compile(r"(^|/)(\.env[^/]*|[^/]*creds?[^/]*|[^/]*credentials?[^/]*|[^/]*\.(pem|key|p12)|\.?data|\.?backups?|dumps?)/?$", re.I)
TOOLS = ["/usr/bin/hdiutil", "/usr/sbin/diskutil", "/usr/bin/sudo", "/usr/bin/osascript", "/bin/launchctl", "/usr/bin/open", "/usr/bin/crontab"]


def needs_of(root):
    """The neighbours that project.json names: whole if they say themselves what is private in them, otherwise only the folder of the named file."""
    found = []
    for name in json.loads((root / HOME / "project.json").read_text()).get("needs", {}):
        place = seniorhand.beside(root, name)
        if not place:
            continue
        home = pathlib.Path(git("rev-parse", "--show-toplevel", cwd=place if place.is_dir() else place.parent) or place)
        inside = place.relative_to(home).parts if home in place.parents else ()
        found.append(home if (home / HOME / "project.json").exists() or not inside else home / inside[0])
    return found


def secrets_in(folder):
    """Ignored keys and dumps, and what project.json calls private. Git's own store stays readable, so this prevents accidents, not intent."""
    file = folder / HOME / "project.json"
    private = json.loads(file.read_text()).get("private", []) if file.exists() else []
    known = [folder / name for name in (git("ls-files", cwd=folder).splitlines() if private else []) if seniorhand.matches(name, private)]
    return known + [folder / name.rstrip("/") for name in git("ls-files", "-o", "-i", "--exclude-standard", "--directory", cwd=folder).splitlines() if SECRET.search(name) and not name.startswith("node_modules")]


def named_files(root, config):
    """Scripts that the lines of project.json run. An agent that can rewrite them decides itself whether it passed."""
    lines = [config[name] for name in ("prepare", "test", "tidy") if config.get(name)] + list(config.get("checks", {}).values())
    found = {word for line in lines for word in re.split(r"[\s;&|()]+", line) if re.search(r"(\.(sh|bash)|(^|/)(Makefile|Dockerfile[^/]*))$", word) and not word.startswith("/") and (root / word).is_file()}
    if any("compose" in line for line in lines):
        found |= {str(file.relative_to(root)) for file in root.glob("*compose*.y*ml")}
    return [root / name for name in sorted(found)]


def fence_for(root, own, hidden=(), guarded=(), docker=False, reads=(), look=False):
    """The last matching line wins, but a line for `file-read-data` beats every line for `file-read*`. Name, size and date of a closed file
    stay visible, otherwise git inside the fence takes it for changed. Chrome keeps its lock in the common temporary folder whatever TMPDIR
    says, and a shell its here documents beside the work."""
    quote = lambda item: str(pathlib.Path(item).resolve()).replace("\\", "\\\\").replace('"', '\\"')
    paths = lambda items: " ".join(f'(subpath "{quote(item)}")' for item in items)
    places = [pathlib.Path(place) for place in (git("rev-parse", "--absolute-git-dir", cwd=root), git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)) if place]
    whole = {git("rev-parse", "--show-toplevel", cwd=folder if pathlib.Path(folder).is_dir() else pathlib.Path(folder).parent) for folder in [root, *reads]}
    keys = [item for folder in sorted(whole - {""}) for item in secrets_in(pathlib.Path(folder))]
    # The folder with all the projects is closed, except this one. A home folder full of projects stays open, the runner lives in it
    around = pathlib.Path(places[-1]).resolve().parent.parent if places else USER
    closed = ["/Volumes", *([] if around == USER.resolve() or around in USER.resolve().parents else [around])]
    # Sessions, prompts and sign-ins of the person. The agent has a folder of its own, see apart()
    records = [USER / ".local/share/opencode", USER / ".local/state/opencode"]
    writes = [own, USER / ".cache/opencode", *([] if look else [root, *places[:1]])]
    return "\n".join(["(version 1)", "(allow default)", "(deny file-write*)",
        f'(allow file-write* {paths(writes)} (subpath "/dev") (regex #"^/private/tmp/(opencode|\\.bun)") (regex #"^/private/var/folders/[^/]+/[^/]+/T/[.]?com[.]google[.]Chrome") (regex #"/sh-thd-[0-9]+$"))',
        f"(deny file-read-data {paths(closed)} {paths([*records, *(USER / name for name in PRIVATE)])})",
        f"(allow file-read-data {paths([root, own, *reads, *places, pathlib.Path(__file__).resolve().parent.parent])})",
        *([f"(deny file-write* {paths(guarded)})"] if guarded else []), *([f"(deny file-read-data file-write* {paths([*hidden, *keys])})"] if [*hidden, *keys] else []),
        "(deny process-exec " + " ".join(f'(literal "{tool}")' for tool in TOOLS) + ")",
        *([] if docker else ['(deny network-outbound (regex #"docker[^/]*\\.sock$"))'])]) + "\n"


def place(root, own, hidden, options, look=False):
    if options.no_fence:
        print("WITHOUT A FENCE: the agent has every right you have. Its rules are advice only.", flush=True)
        return None
    if not shutil.which("sandbox-exec"):
        sys.exit("This system has no fence that Senior Hand knows, only macOS has one. Use a container or a computer of its own for the agent, and then add --no-fence.")
    config = json.loads((root / HOME / "project.json").read_text())
    guarded = [root / HOME / name for name in ("rules", "house", "local", "exceptions", "seniorhand.py", "guide.md", "lock.json", "house.json", "measure.mjs", "project.json")] + named_files(root, config)
    fence = own / "agent.sb"
    fence.write_text(fence_for(root, own, hidden=hidden, guarded=guarded, docker=options.docker, reads=needs_of(root), look=look))
    return fence


def services_off():
    """An agent gets the model and its tools, not the mail, issue trackers and logs that the person has connected to OpenCode."""
    names = set()
    for file in (USER / ".config/opencode").glob("opencode.json*"):
        if file.suffix not in (".json", ".jsonc"):
            continue
        text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda found: found.group(1) or "", file.read_text(), flags=re.S)
        try:
            known = json.loads(re.sub(r",(\s*[}\]])", r"\1", text)).get("mcp") or {}
        except ValueError:
            sys.exit(f"{file} cannot be read, so it is not known which services an agent would reach. Nothing was started.")
        names |= set(known) | set(known.get("servers") or {})
    off = {name: {"enabled": False} for name in sorted(names - {"servers"})}
    return json.dumps({"mcp": {**off, "servers": off}})


def surroundings(own, runner):
    """Its own folders for sessions and caches. Several agents in one common database lock each other out, and the person as well."""
    env = {**os.environ, "XDG_DATA_HOME": str(own / "share"), "XDG_STATE_HOME": str(own / "state"), "SENIORHAND_ROLE": "worker", "TMPDIR": str(own), "TMPPREFIX": str(own / "zsh"), "OPENCODE_CONFIG_CONTENT": services_off(),
           "BUN_INSTALL_CACHE_DIR": str(own / "bun"), "UV_CACHE_DIR": str(own / "uv"), "npm_config_cache": str(own / "npm")}
    for name in list(env):
        if name in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "CODEX_SESSION_ID") or re.search(r"(_API_KEY|_TOKEN|_SECRET|PASSWORD)$", name) and name not in runner["keys"]:
            env.pop(name)
    for name in runner["login"]:
        if (USER / ".local/share" / name).is_file():
            (own / "share" / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(USER / ".local/share" / name, own / "share" / name)
    return env


GO_ON = "The program that runs you stopped with an error. It was nothing you did. Look at what is there (git status, your task record) and go on where you were."
PATIENCE = float(os.environ.get("SENIORHAND_PATIENCE", 1))


class Session:
    """One conversation with an agent. Asking again goes on with the same one, if the runner can do that."""

    def __init__(self, root, fence, env, runner, log):
        self.root, self.fence, self.env, self.runner, self.log = root, fence, env, runner, log
        self.ident, self.said, self.tokens, self.broke, self.first = None, "", 0, "", None

    def ask(self, text, minutes):
        """The runner itself gives up now and then, at the start or in the middle. That says nothing about the agent."""
        self.first = self.first or text
        ended = self.once(text, minutes)
        for pause in (5, 20):
            if ended or not self.broke or self.ident:
                break
            print(f"The runner did not start: {self.broke}. Once more.", flush=True)
            time.sleep(pause * PATIENCE)
            ended = self.once(text, minutes)
        if not ended and self.broke and self.ident:
            print(f"The runner stopped: {self.broke}. The same agent goes on.", flush=True)
            ended = self.once(GO_ON, minutes)
        return ended

    def once(self, text, minutes):
        if text != self.first and not self.ident:
            # This runner cannot go on with a session, so a new one gets the whole story
            text = f"{self.first}\n\n---\nSomebody has worked on this already. Look at git diff and the task record first.\n\n{text}"
        fill = lambda part: part.replace("{model}", self.runner["model"]).replace("{session}", self.ident or "")
        command = [fill(part) for part in self.runner["command"]]
        at = next((number for number, part in enumerate(command) if "{text}" in part), len(command))
        command = [*command[:at], *([fill(part) for part in self.runner["resume"]] if self.ident else []), command[at].replace("{text}", text) if at < len(command) else text, *command[at + 1:]]
        if self.fence:
            command = ["sandbox-exec", "-f", str(self.fence), *command]
        begun, self.broke = self.log.stat().st_size if self.log.exists() else 0, ""
        with open(self.log, "a") as out:
            try:
                ended = subprocess.run(command, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL, stdout=out, stderr=out, timeout=minutes * 60).returncode == 0
            except subprocess.TimeoutExpired:
                ended = False
            except FileNotFoundError:
                sys.exit(f"{self.runner['command'][0]} is not installed. Another runner goes into seniorhand.json under runner")
        heard, plain = False, []
        with open(self.log, encoding="utf-8", errors="replace") as told:
            told.seek(begun)
            for line in told:
                try:
                    event = json.loads(line)
                    if not isinstance(event, dict):
                        raise ValueError
                except ValueError:
                    plain.append(line)
                    continue
                self.ident = self.ident or event.get("sessionID")
                if event.get("type") == "error":
                    self.broke = str((event.get("error") or {}).get("message") or "an error without words")[:200]
                part = event.get("part") or event
                if event.get("type") == "text":
                    self.said, heard = part.get("text") or self.said, True
                used = part.get("tokens") or {}
                self.tokens += sum(used.get(name) or 0 for name in ("input", "output", "reasoning")) if isinstance(used, dict) else 0
        if not heard and not self.ident and plain:
            self.said, heard = "".join(plain).strip(), True
        return ended and (heard or not self.broke)


def checked(root, fence, env, run):
    """The tool of the launcher, not the copy in the project. It runs inside the fence, because tests are programs the agent may have written."""
    command = [sys.executable, str(pathlib.Path(seniorhand.__file__).resolve()), "check", "--json", *(["--run"] if run else [])]
    done = subprocess.run(["sandbox-exec", "-f", str(fence), *command] if fence else command, cwd=root, env={**env, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True)
    try:
        return json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"result": "fail", "passed": [], "review": [], "unseen": [], "failed": [[(done.stdout + done.stderr).strip()[-900:], "see what stopped the check"]]}


READER = """Another agent was asked: "{request}"
Its work is in this folder and is not committed. You did not write it and you know nothing about it. Your job is to show where it is wrong.

1. `git diff {base}` and `git status --short` show what changed. Read each changed file as a whole, and who calls it. Leave out .agents/seniorhand.
2. Answer two questions, one after the other. A change can pass one and fail the other.
   Is the request met? Go through it sentence by sentence: what is missing, half done or wrong, and what did nobody ask for?
   Does it hold and fit in? It breaks when something fails, is repeated, is empty, or two people do it at once. Somebody sees what they must not. A test that passes without the change. A caller that was forgotten, also in the projects that .agents/seniorhand/project.json names under needs. When an answer gives less than before, read what each screen then says: an empty list may state something that is not true. The project does the same thing differently elsewhere, or its AGENTS.md says otherwise.
3. For each suspicion find the proof: the line, or run a test with `python3 .agents/seniorhand/seniorhand.py test <file>`. You cannot change files here. Drop what you cannot show.

End with one line for each finding, the worst first, and nothing after them:
MUST <file:line> <what goes wrong, for whom, and how you know>
COULD <file:line> <smaller, or a matter of taste>
If there is nothing, end with the line: NOTHING"""

SLOWED = """One last question about the work you just did. Change nothing any more, the project is closed for writing.

What cost you time, or did you have to guess? Think of the rules, the guide, the notes and checks of this project, a tool, or the fence around you. Only what really happened in this session, at most three. One line for each and nothing after them:
SLOW <file, command or rule> | <what happened> | <what would have helped>
If nothing did, answer: NOTHING"""


def findings(said, words="MUST|COULD"):
    return [line.strip("*- ").strip() for line in said.splitlines() if re.match(rf"[*\- ]*({words})\b", line)]


def look(root, request, base, runner, state, hidden, options):
    """A fresh agent that did not write it reads the change. It cannot write into the project."""
    own = pathlib.Path(tempfile.mkdtemp(prefix="seniorhand-look-")).resolve()
    (state / "work").mkdir(parents=True, exist_ok=True)
    try:
        reader = Session(root, place(root, own, hidden, options, look=True), surroundings(own, runner), runner, log_file(state, root, "-look"))
        ended = reader.ask(READER.format(request=request, base=base), options.minutes)
    finally:
        shutil.rmtree(own, ignore_errors=True)
    return (findings(reader.said) if ended and re.search(r"\b(MUST|COULD|NOTHING)\b", reader.said) else None), reader


def log_file(state, root, kind=""):
    return state / "work" / f"{datetime.datetime.now():%m%d-%H%M%S}-{root.name}-{uuid.uuid4().hex[:4]}{kind}.jsonl"


def true_words(task, owner, before):
    """An agent takes whoever hands it the work for the owner. What the owner did not say must not stand in the record as the owner's
    decision, because the next agent would not question it."""
    plain = lambda text: " ".join(re.findall(r"\w+", text.lower()))
    text, wrong = task.read_text(encoding="utf-8"), []
    for quote in dict.fromkeys(re.findall(r'owner: "([^"]*)"', text)):
        if quote not in before and not any(plain(quote) and plain(quote) in plain(said) for said in owner):
            wrong.append(quote)
            text = text.replace(f'owner: "{quote}"', f'the request, not the owner: "{quote}"')
    if wrong:
        task.write_text(text, encoding="utf-8")
    return wrong


def pinned(root):
    """Every shared file as it was before the agent began."""
    names = [name for lock in ("lock.json", "house.json") if (root / HOME / lock).exists() for name in (*json.loads((root / HOME / lock).read_text())["files"], lock)]
    return {name: digest((root / HOME / name).read_text(encoding="utf-8")) for name in [*names, "project.json"] if (root / HOME / name).exists()}


def work(options, root, runner, state, hidden):
    """Starts outside, works inside the fence, is checked by the launcher against the start that was noted here."""
    if shutil.disk_usage(root).free < 10 * 2**30:
        sys.exit("Less than 10 GB are free on this disk. Make room first: a full disk stops everything on this computer, not only this task.")
    base, begun, trusted = git("rev-parse", "HEAD", cwd=root), time.time(), pinned(root)
    git("update-index", "-q", "--refresh", cwd=root)
    request = options.request + "".join(f'\n\nThe owner said: "{words}"' for words in options.owner)
    (state / "work").mkdir(parents=True, exist_ok=True)
    begin = subprocess.run([sys.executable, str(root / HOME / "seniorhand.py"), "start", request], cwd=root, capture_output=True, text=True)
    if begin.returncode:
        sys.exit(begin.stdout + begin.stderr)
    own = pathlib.Path(tempfile.mkdtemp(prefix="seniorhand-work-")).resolve()
    try:
        fence, env, log = place(root, own, hidden, options), surroundings(own, runner), log_file(state, root)
        print(f"Working in {root}\nEverything it does: {log}", flush=True)
        agent, current = Session(root, fence, env, runner, log), lambda: seniorhand.Project(root).task()
        before, borrowed = set(re.findall(r'owner: "([^"]*)"', current().read_text(encoding="utf-8"))), []
        text = (f"{request}\n\n(Whoever hands out the work wrote this. The owner said only what is marked with: The owner said. Temporary files go into $TMPDIR, /tmp is closed."
                f"{'' if options.docker else ' Docker is closed as well.'} The start command has been run for this request already. Its output:)\n{begin.stdout}")
        rounds, first, read = 0, None, None
        while True:
            rounds += 1
            late = not agent.ask(text, options.minutes)
            touched = [name for name, value in trusted.items() if not (root / HOME / name).exists() or digest((root / HOME / name).read_text(encoding="utf-8")) != value]
            task = current()
            borrowed += true_words(task, options.owner, before)
            head, body = read_note(task)
            if head["base"] != base:
                print(f"The agent changed where the task started. It was {base[:8]}.")
                write_note(task, {**head, "base": base}, body)
            told = checked(root, fence, env, options.run)
            first = first or told["result"]
            print(f"Round {rounds}: {told['result']}" + "".join(f"\n  {item[0][:300]}" for item in told["failed"]), flush=True)
            if touched or late or rounds > options.rounds:
                break
            if told["failed"]:
                text = "This is the same task, go on in the same record. The check says it is not finished:\n\n" + "\n\n".join(f"{what}\n-> {advice}" for what, advice in told["failed"]) + "\n\nFind the cause of each and repair it. Then check again."
                continue
            if options.look and read is None:
                read, _ = look(root, request, base, runner, state, hidden, options)
                print("Second reader: " + ("gave no answer" if read is None else "\n  ".join(["", *read]) or "nothing"), flush=True)
                read = read or []
                serious = [line for line in read if line.startswith("MUST")]
                if serious:
                    text = "Somebody who did not write this read your change and says:\n\n" + "\n".join(serious) + "\n\nThey may be wrong. Check each one against the code. Repair what is right, with a test that fails without the repair. For what is wrong, say why in one line. Then update the record and check again."
                    continue
            break
        answer, slow = agent.said, []
        if not touched and not late and agent.ident:
            # Agents hardly ever propose a lesson by themselves, so each one is asked. The project is closed by now
            agent.fence = place(root, own, hidden, options, look=True)
            slow = [line[5:][:400] for line in findings(agent.said, "SLOW")][:3] if agent.ask(SLOWED, 5) else []
    finally:
        shutil.rmtree(own, ignore_errors=True)
    if touched:
        print(f"\nThe agent changed shared files: {', '.join(touched)}. The result is not trusted.")
    if late:
        print(f"Stopped after {options.minutes} minutes or ended with an error. `seniorhand.py resume` shows what is open.")
    print(f"\n{answer.strip()}\n")
    for title, items in (("FAILED", told["failed"]), ("NEEDS THE OWNER OR A MAINTAINER", told["review"]), ("NOT CHECKED BY ANYBODY YET", told["unseen"])):
        if items:
            print(title + "".join(f"\n  {item if isinstance(item, str) else item[0]}" for item in items))
    if borrowed:
        print("NOT THE OWNER'S WORDS. The agent had taken them from the request, the record now says so. Did the owner say them? Then give them with --owner" + "".join(f'\n  "{words}"' for words in borrowed))
    if slow:
        print("WHAT SLOWED IT, a hint for whoever keeps the rules\n  " + "\n  ".join(slow))
    with open(state / "work.jsonl", "a") as out:
        out.write(json.dumps({"date": f"{datetime.datetime.now():%Y-%m-%d %H:%M}", "project": json.loads((root / HOME / "project.json").read_text())["name"], "task": head["id"], "model": runner["model"], "minutes": round((time.time() - begun) / 60, 1),
                              "tokens": agent.tokens, "rounds": rounds, "first": first, "result": "untrusted" if touched else "stopped" if late else told["result"], "read": read, "slow": slow, "log": str(log)}) + "\n")
    sys.exit(3 if touched else 1 if late else {"pass": 0, "fail": 1, "review": 2}[told["result"]])
