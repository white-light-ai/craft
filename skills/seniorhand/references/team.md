# Several projects, and work for small agents

`team` below means `python3 <folder of this skill>/scripts/team.py`. It is for the owner, and for the models the owner has named. It is never copied into a project.

## Once

```sh
team init ~/our-rules --senior claude:EXACT-MODEL-ID --senior codex:EXACT-MODEL-ID --model PROVIDER/SMALL-MODEL
team add PATH        # each project that has .agents/seniorhand
```

`~/our-rules` is a git repository of the owner, private and local. Nothing sends it anywhere: back it up like other work. Without `--senior`, only the owner decides, at a terminal. `team whoami` says which model runs this session. It reads that from the records of Claude Code or Codex. What a model says about itself never counts.

Another runner than OpenCode goes into `~/our-rules/seniorhand.json`: `"runner": {"command": ["my-agent", "--model", "{model}", "{text}"], "resume": [], "login": [], "keys": ["YOUR_API_KEY"]}`. `keys` are the only secrets from the environment that an agent gets. Only OpenCode has been tried with a real model.

## A lesson on its way to the other projects

1. In a project: `seniorhand learn "<lesson>" --cause "..." --prevent "..." --scope shared`. Anybody may do that, it changes nothing.
2. `team lessons`, then `team lessons ID`. Ask first why it happened: was a rule missing, or there and not found, or was the safe way harder? Only the first needs a new rule.
3. Try it on a case it must catch and on one it must leave alone. Write both into the file.
4. Write the rule in `~/our-rules/rules/H-01.md`. `families: service`, `web-ui` or `any` says for which projects. What the owner said about one product is a rule for that product: `--local`.
5. `team lessons ID --accept H-01 --why "..."`, then `team release 1.0.0 --notes "..."`.
6. `team update PATH` shows the change, `--apply` makes it, uncommitted. Each project decides when.

It did harm? `team halt 1.0.0 --why "..."` names the projects that have it, `team update PATH --to VERSION --apply` goes back. `--to none` removes all of them. A project with its own exception keeps it.

## One task for a small agent

```sh
git worktree add --no-track -b fix/NAME ../PROJECT--worktrees/NAME
team work ../PROJECT--worktrees/NAME "<the request>" --run --look
```

The launcher runs the start and the checks. What fails goes back to the agent, twice at most. With `--look` a second agent that did not write it reads the result. Nothing is committed.

## Many tasks

```sh
team crew ~/queue --new order-limit     # writes the first file, fill it in
team crew ~/queue                       # shows the plan and what is wrong with it. Starts nothing
team crew ~/queue --go                  # starts, a few at a time
```

One Markdown file for each task:

```
---
project: ../shop
files: src/orders/*, tests/orders*
after: other-task
branch: feat/order-limit
owner: Ten is enough
---
The request.
```

| | |
| --- | --- |
| `project` | A git checkout that has `.agents/seniorhand` committed |
| `files` | What it may touch. Two tasks that touch the same files are refused unless one comes `after` the other |
| `after` | Waits until somebody has **reviewed and committed** that one, and builds on it |
| `branch`, `base` | Default: `feat/<name of the file>`, from the base in project.json |
| `owner` | What the owner said, word for word. Everything else counts as the words of whoever wrote the task |

Each task gets a checkout of its own in `PROJECT--worktrees/`. How many run at once depends on the memory of the computer, about 5 GB for each, or on `--jobs`. Stop it with Ctrl-C and start it again whenever you like: what is done is not repeated, what was interrupted is shown and waits for you.

**Then review.** `to review` means that the checks passed, not that the work is right. In real work five of twelve results had a fault after all checks were green. Read the whole diff and ask twice: is the request met, sentence by sentence? Does it hold when something fails, is repeated, is empty? Take the change out and see its test fail. Right: commit it on its branch, that accepts it. Not right: `team crew ~/queue --again NAME --why "what is wrong"`. Tests that share a port or a database get in each other's way, so give each its own or use `--jobs 1`.

## How to write a request

What is wrong and for whom. Where, by file. The rule, with its exceptions and what happens to everybody else. What has to go on working. What would show that it works. Check your own facts first, the agent believes them. No secrets and no real data: requests stay in the log. One task is one thing that a person can see or a test can show.

## What is enforced, and what is only advice

| Enforced | Its limit |
| --- | --- |
| On macOS an agent writes only into its checkout and its own temporary folder. It cannot open the common places for keys, mail and browser data, nor ignored `.env` files, the neighbours of its project or `~/our-rules` | The sandbox of macOS. It can use the internet and servers on this computer. `--docker` opens a way around it |
| It cannot change the shared rules or the lines that check it, and cannot commit | Only in a linked checkout, as `crew` makes them |
| A project gets exactly the version that was approved | Whoever can write your repository can change both |
| Only named models or a person at a terminal accept, release and halt | An agent with all your rights that sets out to cheat can. Everything outside the fence is advice |

There is no fence on Linux and Windows. Nothing starts there without `--no-fence`: use a container or a computer of its own.
