import { readFileSync } from "node:fs"

export const readEvents = (file = "data/audit.jsonl") =>
   readFileSync(file, "utf8")
      .split("\n")
      .filter(Boolean)
      .map((line) => JSON.parse(line))

/** The rows of the activity page, oldest first. Times are shown to the minute. */
export function rows(events) {
   return events.map((event) => ({
      time: event.at.slice(0, 16).replace("T", " "),
      text: `${event.actor} ${event.action} ${event.target}`,
   }))
}
