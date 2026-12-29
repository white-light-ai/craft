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

It works with any agent that reads `AGENTS.md` or skills, and by hand. It needs git and Python 3.9 or later, installs nothing, works offline and sends nothing anywhere.

## Install the skill

```sh
npx skills add white-light-ai/seniorhand                      # most agents
gh skill install white-light-ai/seniorhand seniorhand              # GitHub CLI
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

## Set up a project

Ask your agent to "set up Senior Hand in this project", or do it yourself:

```sh
git clone https://github.com/white-light-ai/seniorhand
python3 seniorhand/skills/seniorhand/scripts/setup.py path/to/project           # shows what would change
python3 seniorhand/skills/seniorhand/scripts/setup.py path/to/project --apply   # does it, uncommitted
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

In small trials, on the mistakes it was written for: 24 of 24 with the rules, 15 of 24 without. On ordinary tasks there was no measurable gain, and it cost three to four times the time and tokens. An early version did harm in two cases. The numbers, and what they do not show, are in [docs/results.md](docs/results.md).

Use it where a wrong change is expensive. For a throwaway script it is too much.

## Who decides

Agents do the work, keep the record and propose lessons with `seniorhand learn`. A proposal changes nothing by itself. The owner, or a stronger model or person the owner has named, tries it on a case it must catch and one it must leave alone, and only then makes it a rule. This is a procedure. Nothing in this version checks which model is asking.

A lesson stays in its project. Carrying it into your other projects is still done by hand.

## What it is not

A passed check means the record is complete. It does not mean the work is right. Senior Hand is advice plus checks, not a sandbox: an agent that sets out to cheat can. `seniorhand check --run` executes the commands in `project.json`, so read that file first in a repository you do not trust.

## Contributing

Changes here are made by coding agents. Give yours [CONTRIBUTING.md](CONTRIBUTING.md) and say what you need.

Version 1.0.0 was called craft. To move a project: `git mv .agents/craft .agents/seniorhand`, remove the section between the `craft:start` and `craft:end` marks, and run the setup with `--apply --discard`.

MIT licensed. Parts of the method took ideas from the [skills of Matt Pocock](https://github.com/mattpocock/skills) (MIT).
