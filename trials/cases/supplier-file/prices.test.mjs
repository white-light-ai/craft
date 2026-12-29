import assert from "node:assert/strict"
import { test } from "node:test"
import { readExport } from "./prices.mjs"

test("reads our own export", () => {
   assert.deepEqual(readExport("Soap;2.50\nBrush;4\n"), [{ name: "Soap", price: 2.5 }, { name: "Brush", price: 4 }])
})
