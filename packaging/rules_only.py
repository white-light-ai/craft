#!/usr/bin/env python3
"""Writes the reference pages of the text-only plugin from the shared rules.   python3 packaging/rules_only.py [--check]

That plugin has no program in it, so a sentence that names the tool is replaced here by what an agent does by hand.
A sentence that changed at its source stops this script, so that the two editions cannot drift apart unseen."""
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "skills/seniorhand/project"
TARGET = REPO / "plugins/seniorhand-rules/skills/seniorhand-rules/references"

BY_HAND = {
    "C-02": [("`seniorhand check` lists removed assertions, skips, hidden failures and changed baselines.",
              "Read your whole diff once only for this: removed assertions, skips, hidden failures, changed baselines.")],
    "C-03": [("`.agents/seniorhand/examples/cut-private.mjs` does all of that, where a project has it: copy it, do not write your own. ",
              "If the project already has a helper that does this, use it. ")],
    "U-01": [("look it up first: `seniorhand why <word>`.", "look it up first, in the project's decisions and in its commit messages.")],
    "U-03": [("Measure the page before and after with the same size and data: `seniorhand measure <address> --save before`, then `--against before`.",
              "Measure the page before and after with the same size and data: position, width, height and gaps of the parts you touch and of their neighbours."),
             ("The task file has the measurements", "Your report has the measurements")],
    "W-04": [("`seniorhand check` follows every relative link in the instructions and reports those that lead to nothing.",
              "Every file that your instructions name was opened, or is listed in your report as missing.")],
    "W-05": [("`seniorhand check` lists files outside the task.", "Go through the list of changed files one by one.")],
    "design": [("A small choice needs one `seniorhand decide` row, not this page.", "A small choice needs one line with its reason, not this page."),
               (" (`seniorhand why <word>`)", " (its decisions, its commit messages)")],
    "ui": [("- `seniorhand why <word>` for earlier corrections. Read", "- Search the project's decisions and commit messages for earlier corrections. Read"),
           ("- Save the present state: `seniorhand measure <address> --save before`. Add `--in \"<selector>\"` for one part.",
            "- Write down the present state: position, width, height and gaps of the parts you will touch and of their neighbours."),
           ("- Write in the task file: what", "- Write down: what"),
           ("- `seniorhand measure <address> --against before`. Each line that changed", "- Measure the same parts again, at the same size and with the same data. Each number that changed"),
           ('`--do "lose:POST /path"`, `--do "fail:POST /path"`, `--do "slow:GET /path"`.', "the answer to a save gets lost, a save is refused, the data comes slowly."),
           ("take one with `--shot NAME.png`, open it,", "take one, open it,"),
           ("- Corrected? `seniorhand learn`, with before,", "- Corrected? Write it where the project keeps its decisions, with before,"),
           ("`examples/operations.html` and `examples/first-setup.html` each have a good and a poor version of the same content. They teach a method. They are nobody's taste and no template.",
            "The same care leads to opposite screens. This teaches a method. It is nobody's taste and no template.")],
}


def by_hand(name, text):
    for old, new in BY_HAND.get(name, []):
        if text.count(old) != 1:
            sys.exit(f"{name}: this sentence is no longer there exactly once. Correct BY_HAND in packaging/rules_only.py.\n  {old}")
        text = text.replace(old, new)
    left = re.search(r"`?seniorhand|\.agents|\.mjs|\.py\b|--[a-z]+ ", text)
    if left:
        sys.exit(f"{name}: still names the tool near: {text[max(0, left.start() - 60):left.end() + 60]!r}")
    return text


def pages():
    for file in sorted((SOURCE / "rules").glob("*.md")):
        _, head, body = file.read_text().split("---\n", 2)
        title = re.search(r"^title: (.*)$", head, re.M).group(1)
        yield f"{file.stem}.md", by_hand(file.stem, f"# {file.stem}: {title}\n\n{body.strip()}\n")
    yield "design.md", by_hand("design", (SOURCE / "design.md").read_text())
    yield "ui.md", by_hand("ui", (SOURCE / "families/web-ui/ui.md").read_text())


def main():
    want = dict(pages())
    have = {file.name: file.read_text() for file in TARGET.glob("*")} if TARGET.is_dir() else {}
    if "--check" in sys.argv[1:]:
        old = sorted(name for name in want.keys() | have.keys() if want.get(name) != have.get(name))
        if old:
            sys.exit("Run python3 packaging/rules_only.py. Not as the shared rules have it: " + ", ".join(old))
        return
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in have.keys() - want.keys():
        (TARGET / name).unlink()
    for name, text in want.items():
        (TARGET / name).write_text(text)
    print(f"{len(want)} pages written")


if __name__ == "__main__":
    main()
