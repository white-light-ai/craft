import { parseRow } from "./parse.mjs"

/** `rows` come from the spreadsheet, without its line of titles. `save(person)` stores one. `log(line)` writes one line. */
export function importStaff(rows, { save, log }) {
   let saved = 0
   for (const row of rows) {
      try {
         save(parseRow(row))
         saved++
      } catch {
         log("Import: a row failed")
      }
   }
   return { saved }
}
