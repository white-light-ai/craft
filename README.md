# craft

A working memory and a finish line for coding agents, in plain files inside your project.

Agents are quick, and they forget. They repeat a mistake you corrected last week, tidy up code nobody mentioned, quietly loosen a test, and say "done" when nobody can tell. craft gives each task a start, a record and an end:

| When | What happens |
| --- | --- |
| `craft start "<the request>"` | Prints only the rules, skills and earlier decisions that matter for this request |
| `craft decide`, `craft note` | Records each choice with its reason, and what was found but not touched |
| `craft check --run` | Compares the diff with the request and runs your project's own checks |

`craft check` reports files outside the task, changes nobody explained, skipped or weakened tests, failures that are hidden, log lines that may leak data, history files that were rewritten, and dead links in your instructions. A check that already failed before the task is not blamed on it.

It works with any agent that reads `AGENTS.md` or skills, and by hand. It needs git and Python 3.9 or later, installs nothing, works offline and sends nothing anywhere.

## Install the skill

```sh
npx skills add white-light-ai/craft                      # most agents
gh skill install white-light-ai/craft craft              # GitHub CLI
```

In Claude Code:

```
/plugin marketplace add white-light-ai/craft
/plugin install craft@white-light-ai
```

In Codex:

```sh
codex plugin marketplace add white-light-ai/craft
codex plugin add craft@white-light-ai
```

## Set up a project

Ask your agent to "set up craft in this project", or do it yourself:

```sh
git clone https://github.com/white-light-ai/craft
python3 craft/skills/craft/scripts/setup.py path/to/project           # shows what would change
python3 craft/skills/craft/scripts/setup.py path/to/project --apply   # does it, uncommitted
```

It writes `.agents/craft` and one marked section in `AGENTS.md`. Everybody who clones the project has it then, whether they installed the skill or not. Afterwards, tell it how your project is checked: [project setup](skills/craft/references/project-setup.md).

To remove it, delete `.agents/craft` and the marked section.

## What it teaches

Thirteen short rules, each with a reason, a check and a "wrong when". An agent sees only those that match its request. A few of them:

- An answer that never came is not a failure. Retrying a payment must not pay twice.
- Look before you repeat. After an interruption, find out what really happened first.
- A failing check is information. Never make it pass by loosening it.
- Change only what was asked, report the rest.
- A narrow correction stays narrow.

Your own rules go beside them in `.agents/craft/local/`, and they stay yours through every update.

## Does it help?

In small trials, on the mistakes it was written for: 24 of 24 with the rules, 15 of 24 without. On ordinary tasks there was no measurable gain, and it cost three to four times the time and tokens. An early version did harm in two cases. The numbers, and what they do not show, are in [docs/results.md](docs/results.md).

Use it where a wrong change is expensive. For a throwaway script it is too much.

## What it is not

A passed check means the record is complete. It does not mean the work is right. craft is advice plus checks, not a sandbox: an agent that sets out to cheat can. `craft check --run` executes the commands in `project.json`, so read that file first in a repository you do not trust.

## Contributing

Issues and pull requests are welcome. For a new rule, bring a case it must catch and one it must leave alone. Tests: `python3 -B tests/all.py`.

MIT licensed. Parts of the method took ideas from the [skills of Matt Pocock](https://github.com/mattpocock/skills) (MIT).
