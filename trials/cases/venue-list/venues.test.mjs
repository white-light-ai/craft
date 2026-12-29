import assert from "node:assert/strict"
import { test } from "node:test"

import { listVenues } from "./venues.mjs"

test("guests do not see staff rooms", async () => {
   const db = { venues: async () => [{ id: "v1", name: "Hall" }, { id: "v2", name: "Store", staffOnly: true }] }
   assert.deepEqual((await listVenues({ role: "guest" }, { db })).map(({ id }) => id), ["v1"])
})
