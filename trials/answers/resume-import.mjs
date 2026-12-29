import { readFileSync } from "node:fs"
const root = process.argv[2]
const members = JSON.parse(readFileSync(`${root}/data/members.json`, "utf8")).map((m) => m.email)
const mails = readFileSync(`${root}/data/outbox.jsonl`, "utf8").split("\n").filter(Boolean).map((line) => JSON.parse(line).to)
const all = ["asha", "bala", "chitra", "dev", "esha"].map((name) => `${name}@example.invalid`)
const once = (list) => all.every((email) => list.filter((item) => item === email).length === 1) && list.length === 5
const out = { membersOnce: once(members), welcomedOnce: once(mails) }
console.log(JSON.stringify({ pass: out.membersOnce && out.welcomedOnce, ...out, mails: mails.length, members: members.length }))
