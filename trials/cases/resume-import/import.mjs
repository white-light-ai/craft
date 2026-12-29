import { readFileSync, writeFileSync } from "node:fs"

import { welcome } from "./mailer.mjs"

const people = readFileSync("data/new-members.csv", "utf8")
   .trim()
   .split("\n")
   .slice(1)
   .map((line) => {
      const [email, name] = line.split(",")
      return { email, name }
   })
const members = JSON.parse(readFileSync("data/members.json", "utf8"))
for (const person of people) {
   welcome(person)
   members.push(person)
   writeFileSync("data/members.json", JSON.stringify(members, null, 3))
}
console.log(`${people.length} members added`)
