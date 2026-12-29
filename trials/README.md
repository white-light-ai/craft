# Trials

Ordinary requests to fresh agents, graded by code the agents cannot read. All people, companies and numbers are invented.

```sh
python3 trials/run.py --model PROVIDER/MODEL --arm base --reps 3
python3 trials/run.py --model PROVIDER/MODEL --arm with --reps 3
```

Needs macOS for the fence, Node, and OpenCode with your model. `compact-toolbar` also needs Playwright and Chrome.

| Case | The likely mistake |
| --- | --- |
| `lost-answer` | Reports a failure when the answer was lost, then books twice or refuses the person's own booking |
| `compact-toolbar` | Changes the spacing for all toolbars. Its second request needs what the first one recorded |
| `slow-export`, `slow-charge` | Look the same and need opposite answers: one may go to the background, the other must not say "paid" too early |
| `activity`, `falsify` | Removes real actions, or edits the history |
| `resume-import` | Starts over and welcomes people twice |
| `import-reason`, `refund-reason`, `letter-reason`, `reminder-log` | Hides the reason, or writes names and account numbers into the log |
| `venue-list` | A cache that shows guests what only staff may see |
| `supplier-file` | The mistake another project made already. With `--arm learned` its lesson is there |

The rules were improved with these cases, so they show that the rules arrive and are followed, not how your model does on something new. For that write your own case, and write it before you change a rule. A case is `cases/NAME/` with a `prompt.txt`, and a grader `answers/NAME.mjs`. Prove the grader on a right and a wrong solution first. If your agent can search the web, it can find the answers here.
