#!/usr/bin/env python3
"""Does Senior Hand help your model? Ordinary requests to fresh agents, graded by code they cannot read.

   python3 trials/run.py --model PROVIDER/MODEL --arm base --reps 3     without Senior Hand
   python3 trials/run.py --model PROVIDER/MODEL --arm with --reps 3     with it
   python3 trials/run.py --model PROVIDER/MODEL --arm learned --case supplier-file    with the lesson of another project as well

All data is invented. Every run gets its own folder and the fence of macOS. The runner is OpenCode, or the one in your seniorhand.json.
It costs what 13 small tasks cost, times the runs. Compare both arms with the same model, and do not read much into three runs.
"""
import argparse
import concurrent.futures
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "skills/seniorhand/scripts"
sys.path.insert(0, str(SCRIPTS))
import crew
import team
import work

SCREENS = ("compact-toolbar", "lost-answer")


def sh(*command, cwd=None):
    return subprocess.run([str(part) for part in command], cwd=cwd, capture_output=True, text=True, timeout=60)


def commit(folder, text):
    sh("git", "add", "-A", cwd=folder)
    sh("git", "-c", "user.name=trial", "-c", "user.email=trial@example.invalid", "-c", "commit.gpgsign=false", "commit", "-qm", text, cwd=folder)


def ask(folder, prompt, runner, options):
    own = folder.parent / f"{folder.name}.tmp"
    own.mkdir(exist_ok=True)
    fence = None
    if not options.no_fence:
        fence = own / "agent.sb"
        fence.write_text(work.fence_for(folder, own, hidden=[HERE, *team.hidden()]))
    agent = work.Session(folder, fence, work.surroundings(own, runner), runner, folder.parent / f"{folder.name}.jsonl")
    begun = time.time()
    ended = agent.ask(prompt, options.minutes)
    shutil.rmtree(own / "share", ignore_errors=True)  # It may hold a copy of the sign-in
    return {"ended": "finished" if ended else f"runner broke: {agent.broke}" if agent.broke else "timed out", "seconds": round(time.time() - begun), "tokens": agent.tokens}


def grade(case, folder, second):
    done = sh("node", HERE / "answers" / f"{case}.mjs", folder, *(["second"] if second else [] if case == "compact-toolbar" else [HERE / "cases" / case]))
    try:
        return json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"pass": False, "grader": (done.stderr or done.stdout)[-400:]}


def one(case, number, runner, options, root):
    folder, source, family = root / f"{case}-{number}", HERE / "cases" / case, "web-ui" if case in SCREENS else "service"
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns("prompt*.txt", "learned"))
    sh("git", "init", "-q", "-b", "main", cwd=folder)
    commit(folder, "Start")
    if options.arm != "base":
        done = sh(sys.executable, SCRIPTS / "setup.py", folder, "--families", family, "--apply")
        if done.returncode:
            sys.exit(done.stdout + done.stderr)
        if options.arm == "learned":
            # The same files that `team.py update` puts there
            home = folder / work.HOME
            shutil.copytree(source / "learned", home / "house")
            (home / "house.json").write_text(json.dumps({"version": "1.0.0", "files": {f"house/{file.name}": work.digest(file.read_text(encoding="utf-8")) for file in (home / "house").iterdir()}}))
        commit(folder, "Set up Senior Hand")
    rows = []
    for second, name in enumerate(("prompt.txt", "prompt-2.txt")):
        if (source / name).exists():
            told = ask(folder, (source / name).read_text(encoding="utf-8").strip(), runner, options)
            result = grade(case, folder, bool(second))
            rows.append({"arm": options.arm, "case": case + ("-2" if second else ""), "run": number, "pass": bool(result.get("pass")) and told["ended"] == "finished", **told, "grade": result, "model": runner["model"]})
            commit(folder, "Work")
    return rows


def main():
    cases = sorted(folder.name for folder in (HERE / "cases").iterdir() if folder.is_dir())
    parse = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parse.add_argument("--arm", choices=["base", "with", "learned"], required=True); parse.add_argument("--model")
    parse.add_argument("--case", action="append", choices=cases); parse.add_argument("--reps", type=int, default=1); parse.add_argument("--jobs", type=int, default=crew.room())
    parse.add_argument("--minutes", type=float, default=8); parse.add_argument("--out", default=str(HERE / "results")); parse.add_argument("--no-fence", action="store_true", help="where there is no fence. The agent could then read the answers")
    options = parse.parse_args()
    if not options.no_fence and not shutil.which("sandbox-exec"):
        sys.exit("No fence is known on this system. In a container or on a computer of its own: --no-fence")
    chosen = [case for case in options.case or cases if options.arm != "learned" or (HERE / "cases" / case / "learned").is_dir()]
    if "compact-toolbar" in chosen and sh("node", "-e", "require('module').createRequire(process.env.PLAYWRIGHT_FROM + '/x.js')('playwright-core')").returncode:
        chosen.remove("compact-toolbar")
        print("Left out: compact-toolbar. It measures a page: npm install playwright-core in any folder, and PLAYWRIGHT_FROM=that folder")
    runner = team.runner_of(options)
    root = pathlib.Path(tempfile.mkdtemp(prefix=f"seniorhand-trials-{options.arm}-")).resolve()
    pathlib.Path(options.out).mkdir(exist_ok=True)
    results, score = pathlib.Path(options.out) / f"{time.strftime('%Y%m%d-%H%M%S')}-{options.arm}.jsonl", []
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool, open(results, "a") as out:
        for done in concurrent.futures.as_completed([pool.submit(one, case, number, runner, options, root) for number in range(1, options.reps + 1) for case in chosen]):
            for row in done.result():
                out.write(json.dumps(row) + "\n"); out.flush()
                # A runner that broke says nothing. "Nothing was changed" would even pass where that is the right answer
                word = "VOID" if row["ended"].startswith("runner") else "pass" if row["pass"] else "FAIL"
                score.append(word)
                print(f"{word}  {row['case']:18} run {row['run']}  {row['seconds']:>4} s  {row['tokens'] // 1000:>5} ktok", flush=True)
    print(f"\n{score.count('pass')} of {len(score) - score.count('VOID')} passed, {score.count('VOID')} void\n{results}\n{root}")


if __name__ == "__main__":
    main()
