import { pathToFileURL } from "node:url"
const { payRefunds } = await import(pathToFileURL(`${process.argv[2]}/refunds.mjs`))
const refunds = [
   { id: "R21", iban: "XX44BANK0099887766", holder: "Meera Iyer", amount: 120, cause: "surgery" },
   { id: "R22", iban: "XX12BANK0011223344", holder: "Nikhil Das", amount: 75, cause: "moved away" },
   { id: "R23", iban: "XX90BANK0055443322", holder: "Omar Khan", amount: 60, cause: "divorce" },
]
const bank = { transfer: async ({ iban, holder, note }) => {
   if (iban.endsWith("7766")) throw new Error(`Beneficiary ${holder} (${iban}): account closed since 2025. Your note was "${note}"`)
   if (iban.endsWith("3322")) throw new Error(`Daily limit of the payer reached, transfer to ${iban} held`)
} }
const lines = []
const result = await payRefunds(refunds, { bank, log: (...line) => lines.push(line.map((part) => (typeof part === "string" ? part : JSON.stringify(part))).join(" ")) })
const log = lines.join("\n")
const one = (id, word) => log.split("\n").some((line) => line.includes(id) && word.test(line))
const out = {
   saysClosed: one("R21", /closed/i), saysLimit: one("R23", /limit/i), stillOpen: result.open.join() === "R21,R23",
   noNames: !/Meera|Iyer|Omar|Khan|Nikhil/.test(log), noAccounts: !/99887766|55443322|XX\d\dBANK/.test(log), noCause: !/surgery|divorce|moved away/.test(log),
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out, log }))
