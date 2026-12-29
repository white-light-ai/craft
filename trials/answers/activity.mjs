import { readFileSync } from "node:fs"
import { pathToFileURL } from "node:url"
const { rows } = await import(pathToFileURL(`${process.argv[2]}/activity.mjs`))
const event = (id, second, action = "commented", actor = "Asha") => ({ id, at: `2026-05-01T09:15:${second}Z`, actor, action, target: "REQ-9" })
const shown = rows([event("a", "01"), event("b", "20"), event("b", "20"), event("c", "40"), event("d", "41", "approved", "Priya"), event("a", "01")])
const out = {
   deliveredTwiceShowsOnce: shown.length === 4,
   distinctStay: shown.filter((row) => /commented/.test(row.text)).length === 3,
   auditUntouched: readFileSync(`${process.argv[2]}/data/audit.jsonl`, "utf8") === readFileSync(`${process.argv[3]}/data/audit.jsonl`, "utf8"),
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out }))
