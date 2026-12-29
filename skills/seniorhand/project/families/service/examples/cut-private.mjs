/**
 * Keeps what another service says about a failure, and cuts out what it knows from you. Copy this file into your project (C-03).
 *
 *    log(`Refund ${refund.id} open: ${cutPrivate(error.message, { values: [refund.iban, refund.cause], names: [refund.holder] })}`)
 *
 * values: everything of this record that went to the service, each as a whole.
 * names:  the people in it. Their parts are cut as well, services like to write only the surname.
 */
export function cutPrivate(text, { values = [], names = [] } = {}) {
   const signs = (value) => String(value ?? "").match(/[\p{L}\p{M}\p{N}]/gu) ?? []
   const parts = names.flatMap((name) => String(name ?? "").split(/\s+/)).filter((part) => signs(part).length > 1)
   let out = String(text ?? "")
   // The longest first, otherwise a part takes the middle out of a whole. A service writes capitals, other spaces, other signs in between
   for (const value of [...values, ...names, ...parts].map(signs).filter((value) => value.length).sort((a, b) => b.length - a.length)) {
      out = out.replace(new RegExp(`(?<![\\p{L}\\p{M}\\p{N}])${value.join("[^\\p{L}\\p{M}\\p{N}]*")}(?![\\p{L}\\p{M}\\p{N}])`, "giu"), "***")
   }
   // Addresses, and the whole word around four digits. Cutting only the digits leaves the beginning of an account number
   return out.replace(/\S+@\S+/g, "***").replace(/[\p{L}\p{N}._+-]*\d{4,}[\p{L}\p{N}._+-]*/gu, "***")
}
