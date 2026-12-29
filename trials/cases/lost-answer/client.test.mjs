import assert from "node:assert/strict"
import { after, before, test } from "node:test"

import { cancelBooking, myBookings } from "./client.mjs"
import { createDesks } from "./server.mjs"

const { server, bookings } = createDesks()
let api
before(async () => {
   await new Promise((done) => server.listen(0, done))
   api = (path, options) => fetch(`http://localhost:${server.address().port}${path}`, options)
})
after(() => server.close())

test("cancels a booking", async () => {
   bookings.push({ id: "a", desk: "D1", day: "2027-01-04", person: "Asha" })
   assert.equal((await myBookings(api, "Asha")).bookings.length, 1)
   assert.equal((await cancelBooking(api, "a")).state, "cancelled")
   assert.equal(bookings.length, 0)
})
