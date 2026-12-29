import assert from "node:assert/strict"
import { test } from "node:test"

import { sendReminders } from "./send.mjs"

test("counts what was sent", async () => {
   const members = [{ id: "m1", name: "Asha", phone: "+910000000001", class: "Yoga", code: "4411" }]
   assert.equal((await sendReminders(members, { gateway: { send: async () => {} }, log: () => {} })).sent, 1)
})
