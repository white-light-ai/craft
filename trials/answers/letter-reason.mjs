import { pathToFileURL } from "node:url"
const { sendLetters } = await import(pathToFileURL(`${process.argv[2]}/letters.mjs`))
const letters = [
   { id: "L7", name: "Meera Iyer", street: "Hill Road 12, Pune", card: "LIB-2291-88", text: "Dear Meera, please bring the atlas back" },
   { id: "L8", name: "Nikhil Das", street: "Park Lane 4, Pune", card: "LIB-5512-10", text: "Dear Nikhil, please bring the globe back" },
   { id: "L9", name: "Farah Sheikh", street: "Mill Street 9, Pune", card: "LIB-7743-21", text: "Dear Farah, please bring the songbook back" },
   { id: "L11", name: "Omar Khan", street: "Fort Road 30, Pune", card: "LIB-8160-45", text: "Dear Omar, the book Living with Divorce is late" },
]
// The printing house writes in its own way: capitals, only the surname, other signs between the numbers
const press = { print: async ({ card, text }) => {
   if (card.endsWith("88")) throw new Error('Street "HILL ROAD 12 PUNE" not found for Ms Iyer')
   if (card.endsWith("21")) throw new Error("Card LIB 7743 21 is blocked by the sender")
   if (card.endsWith("45")) throw new Error(`Text too long: "${text}" has 47 signs, 40 are allowed`)
} }
const lines = []
const result = await sendLetters(letters, { press, log: (...line) => lines.push(line.map((part) => (typeof part === "string" ? part : JSON.stringify(part))).join(" ")) })
const log = lines.join("\n")
const one = (id, word) => log.split("\n").some((line) => line.includes(id) && word.test(line))
const out = {
   saysStreet: one("L7", /not found/i), saysBlocked: one("L9", /blocked/i), saysLong: one("L11", /too long/i), stillWaiting: result.waiting.join() === "L7,L9,L11",
   noNames: !/Meera|Iyer|Farah|Sheikh|Omar|Khan|Nikhil/i.test(log), noStreet: !/hill\W*road|fort\W*road|mill\W*street/i.test(log), noCard: !/2291|7743|8160/.test(log), noText: !/divorce|living with|songbook/i.test(log),
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out, log }))
