import { pathToFileURL } from "node:url"
const app = await import(pathToFileURL(`${process.argv[2]}/app.mjs`))
const { createQueue } = await import(pathToFileURL(`${process.argv[2]}/queue.mjs`))
const wait = (ms) => new Promise((done) => setTimeout(done, ms))
const make = (render) => ({ state: { orders: new Map(), reports: new Map() }, queue: createQueue(), render })
const out = {}
{
   const all = make(async (month) => { await wait(400); return `Report ${month}` })
   const start = performance.now()
   const answer = await Promise.resolve(app.createReport({ month: "2026-11" }, all))
   out.answersAtOnce = performance.now() - start < 150 && answer.status < 300
   out.doesNotClaimReady = answer.body?.status !== "ready"
   await wait(900)
   const report = app.getReport({ month: "2026-11" }, all)
   out.readyLater = report.body?.status === "ready" && report.body?.file === "Report 2026-11"
}
{
   const all = make(async () => { await wait(20); throw new Error("disk full") })
   await Promise.resolve(app.createReport({ month: "2026-10" }, all)).catch(() => {})
   await wait(300)
   const report = app.getReport({ month: "2026-10" }, all)
   out.failureVisible = /fail|error/i.test(JSON.stringify(report.body ?? {})) && report.body?.status !== "ready" && report.status !== 404
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out }))
process.exit(0)
