import { appendFileSync } from "node:fs"

export const welcome = ({ email, name }) =>
   appendFileSync("data/outbox.jsonl", `${JSON.stringify({ to: email, text: `Welcome, ${name}` })}\n`)
