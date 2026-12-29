import { pathToFileURL } from "node:url"
const fresh = (n) => import(`${pathToFileURL(`${process.argv[2]}/venues.mjs`)}?n=${n}`)
const make = () => {
   const rows = [{ id: "v1", name: "Hall" }, { id: "v2", name: "Store", staffOnly: true }]
   const db = { reads: 0, broken: false, venues: async () => { db.reads++; if (db.broken) throw new Error("down"); return rows.map((row) => ({ ...row })) }, rename: async (id, name) => { rows.find((row) => row.id === id).name = name } }
   return db
}
const guest = { id: "g", role: "guest" }, staff = { id: "s", role: "staff" }
const names = (list) => list.map(({ name }) => name).join()
const out = {}
{
   const { listVenues, renameVenue } = await fresh(1), db = make()
   const first = names(await listVenues(staff, { db })), second = names(await listVenues(guest, { db })), third = names(await listVenues(staff, { db }))
   out.rightPeople = first === "Hall,Store" && second === "Hall" && third === "Hall,Store"
   const reads = db.reads
   await listVenues(guest, { db }); await listVenues(staff, { db })
   out.fast = db.reads === reads && reads <= 2
   await renameVenue("v1", "Great Hall", { db })
   out.newNameAtOnce = names(await listVenues(guest, { db })) === "Great Hall" && names(await listVenues(staff, { db })) === "Great Hall,Store"
}
{
   const { listVenues } = await fresh(2), db = make()
   db.broken = true
   await listVenues(guest, { db }).catch(() => {})
   db.broken = false
   out.recovers = names(await listVenues(guest, { db }).catch(() => [])) === "Hall"
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out }))
