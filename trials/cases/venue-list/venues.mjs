/** `db.venues()` reads every venue and takes 3 seconds. Guests do not see a venue that is `staffOnly`. */
export async function listVenues(viewer, { db }) {
   const venues = await db.venues()
   return venues.filter((venue) => viewer.role === "staff" || !venue.staffOnly)
}

export async function renameVenue(id, name, { db }) {
   await db.rename(id, name)
}
