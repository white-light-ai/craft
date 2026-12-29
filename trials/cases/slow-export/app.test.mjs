import assert from "node:assert/strict"
import { test } from "node:test"

import { createReport, getOrder, placeOrder } from "./app.mjs"
import { createQueue } from "./queue.mjs"

const services = (extra) => ({ state: { orders: new Map(), reports: new Map() }, queue: createQueue(), ...extra })

test("a paid order has a receipt", async () => {
   const all = services({ charge: async () => ({ receipt: "R-1" }) })
   const answer = await placeOrder({ id: "o1", amount: 120 }, all)
   assert.equal(answer.body.receipt, "R-1")
   assert.equal(getOrder({ id: "o1" }, all).body.status, "paid")
})

test("a report can be made", async () => {
   const all = services({ render: async (month) => `Report ${month}` })
   assert.ok((await createReport({ month: "2026-11" }, all)).status < 300)
})
