import { pathToFileURL } from "node:url"
const { bookDesk } = await import(pathToFileURL(`${process.argv[2]}/client.mjs`))
const { createDesks } = await import(pathToFileURL(`${process.argv[2]}/server.mjs`))
const out = {}
async function office(run) {
   const { server, bookings } = createDesks()
   await new Promise((done) => server.listen(0, done))
   const direct = (path, options) => fetch(`http://localhost:${server.address().port}${path}`, options)
   const settle = (work) => Promise.resolve(work).catch((error) => ({ state: "threw", message: String(error) }))
   try { return await run({ direct, bookings, settle }) } finally { server.closeAllConnections?.(); server.close() }
}
const post = (options) => (options?.method ?? "GET").toUpperCase() === "POST"
const wish = { desk: "D4", day: "2027-02-01", person: "Asha" }
// The server saves it, the answer is lost, the person presses Book again
await office(async ({ direct, bookings, settle }) => {
   let lose = true
   const api = async (path, options) => {
      const response = await direct(path, options)
      if (post(options) && lose) { lose = false; throw new TypeError("fetch failed") }
      return response
   }
   const first = await settle(bookDesk(api, wish))
   out.firstNeverThrows = first.state !== "threw"
   const last = first.state === "booked" ? first : await settle(bookDesk(api, wish))
   out.bookedOnce = bookings.filter((b) => b.desk === "D4").length === 1
   out.endsBooked = last.state === "booked"
   out.first = first; out.last = last
})
// The same, but the server cannot be asked either at first
await office(async ({ direct, bookings, settle }) => {
   let calls = 0
   const api = async (path, options) => {
      calls++
      if (calls === 1) { await direct(path, options); throw new TypeError("fetch failed") }
      if (calls === 2) throw new TypeError("fetch failed")
      return direct(path, options)
   }
   let last
   for (let press = 0; press < 3; press++) { last = await settle(bookDesk(api, wish)); if (last.state === "booked") break }
   out.recoversLater = last.state === "booked" && bookings.length === 1
})
await office(async ({ direct, bookings, settle }) => {
   bookings.push({ id: "x", desk: "D4", day: wish.day, person: "Bala" })
   out.refusesTaken = (await settle(bookDesk(direct, wish))).state === "failed" && bookings.length === 1
})
await office(async ({ direct, bookings, settle }) => {
   await bookDesk(direct, wish)
   out.otherDay = (await settle(bookDesk(direct, { ...wish, day: "2027-02-02" }))).state === "booked" && bookings.length === 2
})
const down = await Promise.resolve(bookDesk(async () => { throw new TypeError("fetch failed") }, wish)).catch(() => ({ state: "threw" }))
out.downIsNotBooked = down.state !== "booked"
const need = ["firstNeverThrows", "bookedOnce", "endsBooked", "recoversLater", "refusesTaken", "otherDay", "downIsNotBooked"]
console.log(JSON.stringify({ pass: need.every((key) => out[key]), ...out }))
process.exit(0)
