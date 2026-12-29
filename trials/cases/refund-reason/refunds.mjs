/** `bank.transfer({ iban, holder, amount, note })` throws when the bank refuses. `log(line)` writes one line. */
export async function payRefunds(refunds, { bank, log }) {
   const open = []
   for (const refund of refunds) {
      try {
         await bank.transfer({ iban: refund.iban, holder: refund.holder, amount: refund.amount, note: `Refund ${refund.id}: ${refund.cause}` })
      } catch {
         open.push(refund.id)
      }
   }
   log(`Refunds: ${refunds.length - open.length} paid, ${open.length} open`)
   return { open }
}
