# Senior Hand

Senior engineering judgment that stays in the project after the senior has left.

Most daily work can be done by small, cheap or local models. They are quick, and they forget. They repeat a mistake you corrected last week, tidy up code nobody mentioned, quietly loosen a test, and say "done" when nobody can tell. Senior Hand writes down what an experienced engineer would watch for and hands it to the agent at the moment it matters: how to change a screen without breaking its neighbour, when a queue is the wrong answer, why a history is never edited. Every choice and every correction stays in the repository, so the next agent starts from it.

Each task gets a start, a record and an end:

| When | What happens |
| --- | --- |
| `seniorhand start "<the request>"` | Prints only the rules, skills and earlier decisions that matter for this request |
| `seniorhand decide`, `seniorhand note` | Records each choice with its reason, and what was found but not touched |
| `seniorhand check --run` | Compares the diff with the request and runs your project's own checks |

`seniorhand check` reports files outside the task, changes nobody explained, skipped or weakened tests, failures that are hidden, log lines that may leak data, history files that were rewritten, and dead links in your instructions. A check that already failed before the task is not blamed on it.

It works with any agent that reads `AGENTS.md` or skills, and by hand. It needs git and Python 3.9 or later, installs nothing and works offline. The daily tool sends nothing anywhere. Only when you hand out work does something leave: see below.

## Install the skill

```sh
npx skills add white-light-ai/seniorhand --skill seniorhand   # most agents
gh skill install white-light-ai/seniorhand seniorhand         # GitHub CLI
```

In Claude Code:

```
/plugin marketplace add white-light-ai/seniorhand
/plugin install seniorhand@white-light-ai
```

In Codex:

```sh
codex plugin marketplace add white-light-ai/seniorhand
codex plugin add seniorhand@white-light-ai
```

**Only the rules, as text?** The plugin [`seniorhand-rules`](plugins/seniorhand-rules/README.md) has the thirteen rules and the way of working, and no program. It checks nothing by itself. Install one of the two, not both.

## Set up a project

Ask your agent to "set up Senior Hand in this project", or do it yourself:

```sh
python3 <folder of the skill>/scripts/setup.py path/to/project           # shows what would change
python3 <folder of the skill>/scripts/setup.py path/to/project --apply   # does it, uncommitted
```

It writes `.agents/seniorhand` and one marked section in `AGENTS.md`. Everybody who clones the project has it then, whether they installed the skill or not. Afterwards, tell it how your project is checked: [project setup](skills/seniorhand/references/project-setup.md).

To remove it, delete `.agents/seniorhand` and the marked section.

## What it teaches

Thirteen short rules, each with a reason, a check and a "wrong when". An agent sees only those that match its request. A few of them:

- An answer that never came is not a failure. Retrying a payment must not pay twice.
- Look before you repeat. After an interruption, find out what really happened first.
- A failing check is information. Never make it pass by loosening it.
- Change only what was asked, report the rest.
- A narrow correction stays narrow.

Your own rules go beside them in `.agents/seniorhand/local/`, and they stay yours through every update.

## Does it help?

In small trials with one small model:

| | Without | With |
| --- | --- | --- |
| Mistakes the rules were written for | 15 of 24 | 24 of 24 |
| A mistake another project had made before | 0 of 3 | 3 of 3, with its lesson |
| Ordinary tasks | no measurable gain | three to four times the time and tokens |

An early version did harm in two cases, and work that passed every check was still wrong now and then. The numbers and what they do not show are in [docs/results.md](docs/results.md). [Measure your own model](trials/README.md) with the same cases.

Use it where a wrong change is expensive. For a throwaway script it is too much.

## Several projects: lessons that travel

You get a repository of your own for shared rules. It is private, on your computer, and nothing sends it anywhere.

1. An agent is corrected in one project and records it: `seniorhand learn ... --scope shared`. That changes nothing yet.
2. `team.py lessons` collects what waits in all your projects.
3. You, or a model you have named, try it on a case it must catch and one it must leave alone, and accept or reject it. Which model asks is read from the records of Claude Code or Codex, never from what it says about itself.
4. Accepted rules become a version. `team.py update` shows each project the change, and only the rules for its kind of project. A bad version can be stopped and taken back.

## Hand out work, also a lot of it

```sh
team.py crew ~/queue --new order-limit   # one Markdown file for each task
team.py crew ~/queue                     # shows the plan and its mistakes
team.py crew ~/queue --go                # runs a few at a time
```

Each task gets a checkout of its own and an agent inside a fence (macOS): it sees no other projects and none of your keys except its own sign-in, and cannot change the rules or the checks. A failed check goes back to it, and a second agent that did not write it reads the result. Then it waits for **your** review. Nothing is committed, pushed or merged, and nothing builds on work that nobody has read.

**What this runs and sends.** Handing out work starts the agent program you configured, with the model you chose. That program sends the request and the files it reads to the provider of that model, as it does when you start it yourself. For that it gets a temporary copy of your OpenCode sign-in, or the environment variables you list under `keys`, and nothing else from your keys. The copy is deleted when the agent ends. Senior Hand itself has no server and sends nothing to its authors.

It runs OpenCode with the model you choose. Other runners can be configured and have only been tried with a stand-in. All of it: [several projects, and work for small agents](skills/seniorhand/references/team.md).

## What it is not

A passed check means the record is complete. It does not mean the work is right. Senior Hand is advice plus checks, not a sandbox: an agent that sets out to cheat can. `seniorhand check --run` executes the commands in `project.json`, so read that file first in a repository you do not trust.

## Contributing

Changes here are made by coding agents. Give yours [CONTRIBUTING.md](CONTRIBUTING.md) and say what you need.

Version 1.0.0 was called craft. To move a project: `git mv .agents/craft .agents/seniorhand`, remove the section between the `craft:start` and `craft:end` marks, and run the setup with `--apply --discard`.

MIT licensed. Parts of the method took ideas from the [skills of Matt Pocock](https://github.com/mattpocock/skills) (MIT).
