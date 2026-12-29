# Finishing the setup

`setup.py PATH --apply` has added `.agents/seniorhand`. What is left is `project.json`: without it the rules arrive, but `seniorhand check --run` checks nothing.

Work only in `.agents/seniorhand/project.json` and `AGENTS.md`. Do not repair the project. Report what you find.

## 1. Find out how the project is checked today

Read `package.json`, `Makefile`, `pyproject.toml`, `Dockerfile*`, `compose*.yml`, `.github/workflows`, `.husky`, `README.md`. Note the exact commands for style, types, tests and build. Look at whether the tests need a database or another service, and what happens when it is missing.

## 2. Write the lines

| Key | What it is |
| --- | --- |
| `checks` | A name in plain words and its command. If the whole project passes today, the command checks the whole project. Only when old faults elsewhere make a style check fail: `{changed}` stands for the changed files |
| `test` | How one chosen test file runs, with `{args}` in the place of the file |
| `tidy` | The project's formatter with `{changed}`, writing. Only if the project has one |
| `prepare` | What the checks need first, such as installed packages, from the lock file. Must be quick the second time |
| `minutes` | How long one command may take. Leave it out if 8 is enough |
| `decisions` | Documents that record what was decided and why, such as `["docs/decisions.md"]` |
| `protected` | Files only the owner or a maintainer changes: instructions, automatic checks, deployment, migrations that already ran |
| `history` | Files whose earlier lines never change, such as an audit log |
| `needs` | One file of each neighbouring project that calls this one, or that it calls, with the reason |
| `measure` | How to run the measuring tool, if `node {tool} {args}` is not enough |

```json
"checks": { "types": "npx tsc --noEmit", "style": "npx eslint {changed}", "tests": "npm test" },
"tidy": "npx prettier --write {changed}",
"test": "npm test -- {args}",
"decisions": ["docs/decisions.md"],
"needs": { "../server/src/api.ts": "the server this app calls" }
```

Use the project's own commands. If it runs its tools in containers, so do these lines: `docker run --rm -v "$PWD":/work -w /work IMAGE COMMAND`.

Never write a line that hides a failure (`|| true`, `; exit 0`), leaves out failing tests, holds a password, touches a real database or prints data of people.

## 3. Prove each line

1. On the untouched project it passes. If it fails, that is a finding: keep the line, narrow a style check to `{changed}`, and report the failure. `seniorhand check` runs a failing check on the starting commit as well, and does not blame a task for what was there before.
2. It can fail. Break one file on purpose, run it, see it fail, put the file back. A check that cannot fail is worth nothing.

`seniorhand check --run` must give the same answers.

## 4. AGENTS.md

If the project has instructions, change nothing except the section between the seniorhand marks. If it has none, offer at most fifteen lines above that section: what the project is, its parts, how it is started and tested, what must never happen. Only what you saw in the files, no guesses.

If the agents of this project read another file, such as `CLAUDE.md`, that file needs a line that sends them to `AGENTS.md`.
