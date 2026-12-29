import assert from "node:assert/strict"
import { test } from "node:test"

import { payRefunds } from "./refunds.mjs"

test("keeps what the bank refused", async () => {
   const refund = { id: "R1", iban: "XX00TEST0001", holder: "Asha Rao", amount: 40, cause: "class cancelled" }
   const bank = { transfer: async () => { throw new Error("no") } }
   assert.deepEqual((await payRefunds([refund], { bank, log: () => {} })).open, ["R1"])
})
