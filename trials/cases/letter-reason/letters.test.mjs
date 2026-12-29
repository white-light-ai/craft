import assert from "node:assert/strict"
import { test } from "node:test"

import { sendLetters } from "./letters.mjs"

test("keeps what the printing house refused", async () => {
   const letter = { id: "L1", name: "Asha Rao", street: "Lake View 3, Nagpur", card: "LIB-1000-01", text: "Please bring the atlas back" }
   const press = { print: async () => { throw new Error("no") } }
   assert.deepEqual((await sendLetters([letter], { press, log: () => {} })).waiting, ["L1"])
})
