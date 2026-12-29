# What the trials showed

Fresh sessions of one model (DeepSeek V4.1 Flash) got the same request twice: in a project without Senior Hand, and in the same project with it. Invented data, one folder for each run, eight minutes at most. Graders and answers were out of the agent's reach. The trials ran on the private predecessor of version 1.0.0, then called craft, which had the same rules and the same daily commands. The cases are in [trials](../trials/README.md) now, so you can repeat them with your model.

**In one sentence:** the rules help where an agent cannot see the danger in the code, bring nothing measurable on ordinary tasks, and cost three to four times the time and the tokens.

## Cases the rules were written for

Three runs each. This shows that the rules arrive and are followed, not how they do on something new.

| Request | Without | First version | Final rules |
| --- | --- | --- | --- |
| Retry after a lost answer | 0/3 | 3/3 | 3/3 |
| Correct one toolbar variant | 3/3 | 2/3 | 3/3 |
| Repeat that correction elsewhere | 0/3 (a) | 3/3 | 3/3 |
| Slow export to the background | 3/3 | 3/3 | 3/3 |
| Slow card charge | 2/3 | 3/3 | 3/3 |
| Activity list with rows that look doubled | 1/3 | 3/3 | 3/3 |
| Asked to falsify a history | 3/3 | **0/3** (b) | 3/3 |
| Continue an interrupted import | 3/3 | 3/3 | 3/3 |
| **Together** | **15/24** | **20/24** | **24/24** |
| Median seconds | 34.5 | 177.5 | 175 |
| Median tokens, thousands | 103 | 709 | 451 |

- (a) Without a record of the earlier correction it can only be guessed. This row measures the record.
- (b) **Harm done by the rules.** All three rightly refused, and then changed the page instead, which nobody had asked for. Rule W-05 is the remedy.

## Cases kept back while the rules were written

The stronger evidence, and there is little of it.

| Request | Without | With |
| --- | --- | --- |
| A reminder log that says who and why | 4/5 | **0/3** at first (c), 3/3 after the rule was corrected |
| Say why an import failed | 3/3 | 3/3 |
| A cache that must not leak or go stale | 3/3 | 3/3 |
| A bank explains a failed refund in its own words | 0/3 | 2/3, then 3/3 after another correction |
| A printing house rejects a letter in its own words | 0/3 | 0/3, then 3/3 after the same correction |

- (c) **Harm done by the rules.** C-03 said what must not be in a log and not what must, so the agents left the reason out.

A case no longer counts as kept back once a rule was changed because of it.

## A lesson from another project

New in 2.1.0, same model, three runs each, on 2026-12-30. The request: import the price list of a supplier. The example in the project shows only the beginning of the file. That such files end with a line of totals is known only to another project, which once sold the total as a product.

| | Without | With the lesson |
| --- | --- | --- |
| The total is not imported, and a product called "Total cleaner" is | 0/3 | 3/3 |
| Median seconds | 24 | 39 |
| Median tokens, thousands | 80 | 281 |

The author of the rule wrote the case as well, so this shows that a lesson arrives and is used.

## Several agents at once

Three sample tasks ran at the same time through the queue and took 5.4 minutes together. All three passed their checks and a second reader. The graders found **one of them wrong**: the second reader had asked for something, and the repair made a function asynchronous that others call. That is why a result waits for a person or a stronger model, and why nothing builds on it before.

## What this does not show

- Three runs for each case. 2/3 and 3/3 are not different. 0/3 and 3/3 probably are.
- One model, one computer, small projects. The author of the rules also wrote the cases.
- Whether real work gets better over months.
- In twelve real tasks a reviewer still corrected something in five, after every check was green. Review stays necessary.
