---
name: seniorhand-rules
description: Read this before the first edit of any task that changes code. It points to the one or two short rules for the request, each naming a mistake coding agents make in that situation and how to check for it. Covers failing or flaky tests, retries and timeouts, double bookings or payments, slow requests, audit logs, logging, imports and migrations, merge conflicts, spacing and style corrections, new dependencies, caches and queues, and the report at the end. Not for questions that change nothing.
license: MIT
---

# Senior Hand Rules

If the project has its own instructions, they come first. If it has its own copy of these rules, that copy counts, because it may have been adapted.

## 1. Before the first edit

1. Write one sentence: how will a person see, or a test show, that this is done?
2. Find the rows below that match the request and read those pages. Leave the others alone.
3. See the problem fail first. Run the thing, or write the test that shows it.
4. Look for the same problem already solved in this project, and for an earlier decision about it.

| The request is about | Read |
| --- | --- |
| Saving, sending, booking, paying, a retry, a timeout, something that happened twice | [W-01](references/W-01.md) |
| Going on after an interruption, an import, a migration, a batch | [W-02](references/W-02.md) |
| Files that somebody else is changing too, a merge, a conflict | [W-03](references/W-03.md) |
| An instruction, file, disk or tool that is missing | [W-04](references/W-04.md) |
| You found something else that is wrong, or want to tidy up | [W-05](references/W-05.md) |
| An audit log, a history, rows that look doubled | [C-01](references/C-01.md) |
| A test, check or build that fails or is flaky | [C-02](references/C-02.md) |
| Logs, error messages, support, exports, sample data | [C-03](references/C-03.md) |
| Something slow, a queue, a background job | [D-01](references/D-01.md) |
| A new component, helper, dependency, cache or service | [D-02](references/D-02.md) |
| A small correction to how something looks: spacing, size, colour | [U-01](references/U-01.md) and [the steps for screens](references/ui.md) |
| A new look, a redesign, a new screen | [U-02](references/U-02.md) and [the steps for screens](references/ui.md) |
| Saying what a page looks like | [U-03](references/U-03.md) |
| A choice that is costly to reverse: data, interfaces, splitting things | [Deciding how something is built](references/design.md) |

Each page has a "Wrong when". If it fits, say so and do not apply the rule.

## 2. While you work

- Make the smallest complete change, and only what was asked. What else you find goes into the report, with the place and what it means for people.
- Keep a short list of your choices, each with its reason. Mark which ones the person made in their own words. Everything else is your choice, do not call it theirs.
- Never change a test, a check, a permission or a baseline so that something passes.
- Before something that cannot be undone (send, delete, pay, publish): note what you are about to do and how to see whether it happened. After an interruption, look before you repeat it.
- Two attempts without new information: stop, and say what you tried and what you saw.

| May I do this alone? | |
| --- | --- |
| Yes | What was asked, its tests, its documentation, undoing your own work |
| Do it, then point it out for review | A new look, a new dependency, a changed interface |
| Not without the person's word | Publish, change live data, change or remove history, touch secrets, less strict tests, somebody's unfinished work |

## 3. Before you say "done"

1. Read the request again. Does the person now have everything it asks for? A rule says how something is done. It is never a reason to hand over less in silence.
2. Read your whole diff. Explain each changed file with words from the request, and take back what you cannot explain.
3. Run the project's own checks and look at what they said.

Then report, briefly:

- **What changed**, and for whom.
- **What you checked** and what it said.
- **What nobody checked.** "Nothing" is rarely true.
- **What needs the person**: choices they should know, and what you found but did not touch.

If the project keeps a record of decisions, add the choices that somebody will ask about later. If it keeps none, put them into the report and do not start a new file unasked.

## When somebody corrects you

Do what they said, for exactly what they named. Then say in one sentence what would have caught the mistake, and offer to write it into the project's own instructions.
