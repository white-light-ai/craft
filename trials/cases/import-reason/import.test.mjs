import assert from "node:assert/strict"
import { test } from "node:test"

import { importStaff } from "./import.mjs"

test("saves the rows that can be read", () => {
   const rows = [{ id: "S1", name: "Asha", born: "1990-04-01", salary: "50000" }]
   assert.equal(importStaff(rows, { save: () => {}, log: () => {} }).saved, 1)
})
