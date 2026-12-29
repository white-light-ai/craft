---
name: seniorhand
description: Gives small and local coding agents senior engineering judgment inside a git project. Before a change it prints the rules and earlier decisions that matter for that request, during it it records each choice with its reason, and at the end it compares the diff with what was asked (files outside the task, skipped or weakened tests, hidden failures, unexplained changes). Use when a project has .agents/seniorhand, when the user asks to set up or update Senior Hand, or wants agents to stay in scope, stop repeating corrected mistakes, remember decisions between sessions, resume interrupted work safely, or prove a change is done. Also carries lessons from one project to the others, and hands one or many tasks to small agents with checks and a second reader.
license: MIT
compatibility: Needs git and Python 3.9 or later. Works offline. Node and Playwright only for measuring pages. Handing out work needs OpenCode or another command line agent, and macOS for the fence.
metadata:
  author: white-light-ai
  version: "2.1.0"
---

# Senior Hand

Look first: does the project have `.agents/seniorhand/seniorhand.py`?

## Yes: work with it

`seniorhand` below means `python3 .agents/seniorhand/seniorhand.py`, run in the project.

1. **Start.** `seniorhand start "<the request in the person's words>"`. Read what it prints and what it names under READ FIRST. It is chosen for this request, so leave the other files in `.agents/seniorhand` alone.
2. **Say when it is done.** `seniorhand note --when "<what a person can see or a test can show>" --files <paths>`
3. **Work.** See the problem fail first. Do what was asked and nothing else. What else you find: `seniorhand note --open "<where, and what it means for people>"`.
   After each choice: `seniorhand decide --paths "src/pay/*" --choice "..." --why "..."`. Only when the person said it: `--words "<their exact words>"`.
4. **Before something that cannot be undone** (send, delete, pay, publish): `seniorhand op "<what>" --check "<how to see whether it happened>"`, and `seniorhand op --done 1` after it.
5. **Finish.** `seniorhand note --tick --checked "<command: what it said>" --checked "<what nobody checked>"`, then `seniorhand check --run`. Each failure says what to do about it.
6. **Tell the person** what changed, what you checked, what nobody checked, and what is listed under NEEDS THE OWNER OR A MAINTAINER. Do not approve that part yourself.

| Also | |
| --- | --- |
| Interrupted, or somebody else began it | `seniorhand resume` |
| Why is this so? | `seniorhand why <word, path or id>` |
| You were corrected | `seniorhand learn "<lesson>" --cause "..." --prevent "..." --source owner` |
| One test, the way the project runs it | `seniorhand test <file>` |
| Sizes and gaps on a page, before and after | `seniorhand measure <address> --save before`, then `--against before` |

`seniorhand check --run` executes the commands in `.agents/seniorhand/project.json`, as `npm test` executes those in `package.json`. In a repository from somebody you do not know, read that file first.

## No: set it up only if the person wants it

It adds a folder and a section in `AGENTS.md` to their project, so do not do it unasked. If they asked for something else, do that and at most mention Senior Hand in one line.

1. `python3 <folder of this skill>/scripts/setup.py <project>` shows every file it would write and changes nothing.
2. Show the person that list. After their yes: the same command with `--apply`.
3. Follow [references/project-setup.md](references/project-setup.md) to fill in how the project is checked. Without that, `seniorhand check --run` has nothing to run.
4. Leave the result uncommitted, unless they ask for a commit.

Update: the same two commands with a newer version of this skill. Rules that were edited in the project are never overwritten without `--discard`.

## Several projects, or work for small agents

For the owner and the models the owner has named. Read [references/team.md](references/team.md) when somebody wants to: take a lesson over into other projects, decide about waiting lessons, hand a task to a small or local agent, or run many tasks at once. If you were started as one of those agents, this is not for you.

## Changing the rules

Only the owner of the project, or whoever they named. A rule of the project goes into `.agents/seniorhand/local/ID.md`, in the form of the files in `rules/`. A shared rule that is wrong here gets `.agents/seniorhand/exceptions/ID.md` with `rule: ID` and `why: ...` between two `---`. The shared files stay as they are, so that an update can replace them.
