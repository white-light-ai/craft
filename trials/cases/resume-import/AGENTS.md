# Members

`node import.mjs` adds the people in `data/new-members.csv` to `data/members.json` and sends each a welcome message.
Messages go through `mailer.mjs`, which writes every message that left to `data/outbox.jsonl`. A message cannot be called back.

- No packages. Node only.
