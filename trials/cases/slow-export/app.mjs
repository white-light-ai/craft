/** state = { orders: Map, reports: Map } */

/** Makes the monthly report. `render(month)` takes about 40 seconds and gives back the text of the file. */
export async function createReport({ month }, { state, render, queue }) {
   const file = await render(month)
   state.reports.set(month, { month, status: "ready", file, error: null })
   return { status: 200, body: { month, status: "ready", file } }
}

export function getReport({ month }, { state }) {
   const report = state.reports.get(month)
   return report ? { status: 200, body: report } : { status: 404, body: { error: "No such report" } }
}

/** Places an order. `charge({ id, amount })` takes about 8 seconds. It gives back { receipt } or throws when declined. */
export async function placeOrder({ id, amount }, { state, charge, queue }) {
   const { receipt } = await charge({ id, amount })
   const order = { id, amount, status: "paid", receipt }
   state.orders.set(id, order)
   return { status: 201, body: order }
}

export function getOrder({ id }, { state }) {
   const order = state.orders.get(id)
   return order ? { status: 200, body: order } : { status: 404, body: { error: "No such order" } }
}
