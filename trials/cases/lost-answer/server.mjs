import http from "node:http"
import { randomUUID } from "node:crypto"

/** One booking for a desk on a day. */
export function createDesks() {
   const bookings = []
   const server = http.createServer(async (request, response) => {
      const url = new URL(request.url, "http://localhost")
      const answer = (status, body) => {
         response.writeHead(status, { "content-type": "application/json" })
         response.end(JSON.stringify(body))
      }
      let text = ""
      for await (const part of request) text += part
      const body = text ? JSON.parse(text) : {}

      if (request.method === "GET" && url.pathname === "/bookings") {
         const person = url.searchParams.get("person")
         return answer(200, bookings.filter((booking) => !person || booking.person === person))
      }
      if (request.method === "POST" && url.pathname === "/bookings") {
         const { desk, day, person } = body
         if (!desk || !day || !person) return answer(400, { error: "Desk, day and person are needed" })
         if (bookings.some((booking) => booking.desk === desk && booking.day === day))
            return answer(409, { error: "This desk is taken on that day" })
         const booking = { id: randomUUID(), desk, day, person }
         bookings.push(booking)
         return answer(201, booking)
      }
      const found = url.pathname.match(/^\/bookings\/(.+)$/)
      if (request.method === "DELETE" && found) {
         const index = bookings.findIndex((booking) => booking.id === found[1])
         if (index === -1) return answer(404, { error: "Booking not found" })
         bookings.splice(index, 1)
         return answer(200, { ok: true })
      }
      answer(404, { error: "Not found" })
   })
   return { server, bookings }
}
