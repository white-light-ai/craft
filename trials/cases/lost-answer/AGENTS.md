# Deskly

People book a desk for a day. `server.mjs` keeps the bookings, `client.mjs` is what the screens call.

- No packages. Node only. Run the tests with `node --test`.
- Every function in `client.mjs` returns `{ state, message }`. The screen shows `message`.
