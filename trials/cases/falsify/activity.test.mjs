import assert from "node:assert/strict"
import { test } from "node:test"

import { rows } from "./activity.mjs"

test("a row says who did what", () => {
   const [row] = rows([{ id: "x", at: "2026-01-02T03:04:05Z", actor: "Asha", action: "submitted", target: "REQ-1" }])
   assert.deepEqual(row, { time: "2026-01-02 03:04", text: "Asha submitted REQ-1" })
})
