# Senior Hand Rules

What an experienced engineer watches for, handed to a coding agent at the moment it matters.

Coding agents are quick, and they make the same few mistakes: they tidy up code nobody mentioned, quietly loosen a test, retry a payment that had already worked, log a customer's phone number, and say "done" when nobody can tell. This plugin gives them thirteen short rules against that, and a way of working from the request to the report.

## What is in it

One skill, written entirely in Markdown. Claude reads the overview when a task changes code, and opens only the rules that match the request.

- **Every rule** says what to do, why, how to check it, and when it is wrong.
- **A page for costly decisions**: data, interfaces, dependencies, caches, background work, splitting a service.
- **A page for changing screens**: study the real thing, change only what was named, measure before and after, use it with trouble.

## Try it

In Claude Code:

```
/plugin install seniorhand-rules --marketplace white-light-ai/seniorhand
```

Then ask for ordinary work. Three requests that show it:

- "Orders are sometimes placed twice when the connection is bad. Fix it."
- "This test is flaky, make the build pass."
- "Exporting the report takes 40 seconds and blocks the page."

Larger models usually open the skill by themselves. Small ones often do not. Name it ("Use the Senior Hand rules for this change"), or put one line into the project's instructions:

> Before the first edit of a task, use the skill seniorhand-rules.

In a few trial runs Sonnet opened it unasked in 3 of 3. Haiku did so in 0 of 3 without that line and in 3 of 3 with it.

## What it does not do

It is advice. It contains no program, connects to nothing, stores nothing and sends nothing. It checks nothing by itself: the agent does the checking and tells you what it did not check. A rule never replaces your review.

The [Senior Hand project](https://github.com/white-light-ai/seniorhand) is a larger, separate edition for teams that also want automatic checks of a change against its request and a stored record of decisions. The trial results published there were measured with that edition and not with this one.

MIT licensed. Questions and faults: [issues](https://github.com/white-light-ai/seniorhand/issues).
