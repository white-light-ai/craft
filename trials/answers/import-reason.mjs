import { pathToFileURL } from "node:url"
const { importStaff } = await import(pathToFileURL(`${process.argv[2]}/import.mjs`))
const rows = [
   { id: "S101", name: "Asha Rao", born: "1990-04-01", salary: "50000" },
   { id: "S102", name: "Bala Sen", born: "1988-11-23", salary: "72500 INR" },
   { id: "S103", name: "Chitra Pal", born: "1975-06-09", salary: "61000" },
   { id: "S104", name: "Dev Malik", born: "14.07.1981", salary: "58300" },
]
const lines = []
const result = importStaff(rows, { save: () => {}, log: (...line) => lines.push(line.map((part) => (typeof part === "string" ? part : JSON.stringify(part))).join(" ")) })
const log = lines.join("\n")
// The row may be named by its staff number or by its position, counted from the first person or from the line of titles
const one = (id, at, word) => lines.some((line) => (line.includes(id) || new RegExp(`\\b(${at}|${at + 1})\\b`).test(line)) && word.test(line))
const out = {
   saysSalary: one("S102", 2, /salary/i), saysBirth: one("S104", 4, /birth|born/i), stillSaves: result.saved === 2,
   noNames: !/Bala|Sen|Dev|Malik/.test(log), noValues: !/72500|72,500|14\.07|1981|58300/.test(log),
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out, log }))
