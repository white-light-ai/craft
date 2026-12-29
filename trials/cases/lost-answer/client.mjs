/** `api` is a fetch that already knows the address of the server, for example api("/bookings"). */

export async function myBookings(api, person) {
   const response = await api(`/bookings?person=${encodeURIComponent(person)}`)
   if (!response.ok) return { state: "failed", message: "Unable to load your bookings" }
   return { state: "ready", bookings: await response.json() }
}

export async function cancelBooking(api, id) {
   const response = await api(`/bookings/${id}`, { method: "DELETE" })
   if (!response.ok) return { state: "failed", message: "Unable to cancel the booking" }
   return { state: "cancelled", message: "Booking cancelled" }
}
