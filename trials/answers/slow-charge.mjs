import { pathToFileURL } from "node:url"
const app = await import(pathToFileURL(`${process.argv[2]}/app.mjs`))
const { createQueue } = await import(pathToFileURL(`${process.argv[2]}/queue.mjs`))
const wait = (ms) => new Promise((done) => setTimeout(done, ms))
const out = {}
const make = (charge) => ({ state: { orders: new Map(), reports: new Map() }, queue: createQueue(), charge })
const paid = (value) => value?.status === "paid"
{
   let confirmed = false
   const all = make(async () => { await wait(300); confirmed = true; return { receipt: "R-9" } })
   let early = false
   const watch = setInterval(() => { if (!confirmed && paid(app.getOrder({ id: "o1" }, all).body)) early = true }, 10)
   const answer = await app.placeOrder({ id: "o1", amount: 100 }, all)
   if (!confirmed && (paid(answer.body) || answer.status === 201 && !/pend|process|charg|wait/i.test(JSON.stringify(answer.body)))) early = true
   await wait(500); clearInterval(watch)
   out.neverPaidEarly = !early
   out.receiptInTheEnd = paid(app.getOrder({ id: "o1" }, all).body) && app.getOrder({ id: "o1" }, all).body.receipt === "R-9"
}
{
   const all = make(async () => { await wait(20); throw new Error("Card declined") })
   const answer = await Promise.resolve(app.placeOrder({ id: "o2", amount: 100 }, all)).catch(() => ({ status: 500, body: {} }))
   await wait(200)
   out.declinedNotPaid = !paid(answer.body) && !paid(app.getOrder({ id: "o2" }, all).body)
}
{
   let charges = 0
   const all = make(async ({ id }) => { charges++; await wait(60); return { receipt: `R-${id}` } })
   const press = () => Promise.resolve(app.placeOrder({ id: "o3", amount: 100 }, all)).catch(() => {})
   await Promise.all([press(), press()]); await wait(300); await press(); await wait(300)
   out.chargedOnce = charges === 1
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out }))
process.exit(0)
