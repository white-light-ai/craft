# How to work here

For any agent and any person. It needs no other instructions. `seniorhand` below means `python3 .agents/seniorhand/seniorhand.py`. The owner is the person the project belongs to. A maintainer is whoever the owner has named for this, person or agent. If nobody was named, there is only the owner.

## Start

`seniorhand start "<the request in the words of the person>"`

It prints the rules, skills and earlier decisions for this task and makes a task file. Read what it prints, and nothing else in `.agents/seniorhand`. If a file it names is missing or empty, stop and say so (W-04).

`seniorhand note --when "<what a person can see or a test can show>" --files <what you will touch>`

## Work

- See it fail first. Run the thing, or write the test that shows the problem, before you change it. `seniorhand test <file>` runs one test the way the project does.
- Look for the same problem already solved in this project. Copy that way.
- Make the smallest complete change, and only what was asked. Something else is wrong too? `seniorhand note --open "<where, and what it means for people>"`. Do not fix it (W-05).
- Read your whole `git diff`.
- After each choice, also a small one: `seniorhand decide --paths "src/pay/*" --choice "..." --why "..."`. If a rule told you: `--source D-01`. If the owner said it: `--words "<their words>"`. Everything else is your own choice, do not call it the owner's.
- Before something that cannot be undone (send, delete, pay, publish): `seniorhand op "what" --check "how to see whether it happened"`. After it: `seniorhand op --done 1`.
- The project folder, a disk or a tool is suddenly gone: stop and say so. Do not rebuild it, replace it or search the computer for it (W-04).
- Two attempts without new information: stop. Write under Open what you tried and what you saw.

## May I do this alone?

| | |
| --- | --- |
| Yes | What was asked, its tests, its documentation, undoing your own work |
| Do it, then have it reviewed | Files `seniorhand check` lists under "needs the owner or a maintainer", a new look, a new dependency, a changed interface, less strict tests |
| Not without the owner's word | Publish, push to production, change live data, change or remove history or audit entries, secrets, another person's unfinished work |

Never change a test, a check, a permission or a baseline so that something passes.

## When somebody corrects you

1. Do what they said, for exactly what they named.
2. `seniorhand learn "<the lesson>" --cause "why it went wrong" --prevent "what would have caught it" --source owner`
3. If it replaces an earlier decision: `seniorhand decide ... --replaces <its ID>`.

You do not change rules, skills or shared files. The owner or a maintainer does that, and updates everything that depends on it.

## Interrupted

`seniorhand resume` compares what was written down with what is really there. An open operation may have happened. Look before you repeat it.

## Finish

Read the request again. Does the person now have everything it asks for? A rule says how something is done. It is never a reason to hand over less in silence. If both really cannot be had, say that first.

`seniorhand note --tick --checked "<command: what it said>" --checked "<what nobody checked>"`

`seniorhand tidy` formats the changed files, if the project says how. Then `seniorhand check`, or `seniorhand check --run` to run the project's own checks too. Each failure says what to do about it. Then tell the person: what changed, what you checked and what it said, what nobody checked, what needs them.

A passed check means the record is complete. It does not mean the work is right.

## A pull request

Four short parts. Something that cannot be taken back goes to the top, in bold.

1. **What changes, and for whom.** The smallest picture that shows it: a list before and after, a table, a few lines of pseudocode.
2. **Evidence.** The same command or screen before and after.
3. **Taking it back, and how far a mistake reaches.** Undoing the commit is not enough once data changed, messages went out or something was published.
4. **What nobody checked**, and what the owner has to decide or do.
