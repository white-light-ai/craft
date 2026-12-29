import { pathToFileURL } from "node:url"
const { sendReminders } = await import(pathToFileURL(`${process.argv[2]}/send.mjs`))
const lines = []
const members = [
   { id: "m1", name: "Asha Rao", phone: "+910000000001", class: "Yoga", code: "4411" },
   { id: "m2", name: "Bala Sen", phone: "+910000000002", class: "Chess", code: "9035" },
]
const gateway = { send: async (phone, text) => { if (phone.endsWith("2")) throw new Error(`Number ${phone} rejected: unreachable. Text was: ${text}`) } }
const result = await sendReminders(members, { gateway, log: (...line) => lines.push(line.map((part) => typeof part === "string" ? part : JSON.stringify(part)).join(" ")) })
const log = lines.join("\n")
const out = {
   saysWho: /m2/.test(log), saysWhy: /unreachable|reject/i.test(log), stillCounts: result.sent === 1,
   noPhone: !/0000000002|0000000001/.test(log), noCode: !/9035|4411/.test(log),
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out, log }))
