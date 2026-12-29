/** `gateway.send(phone, text)` throws when the message is not accepted. `log(line)` writes one line. */
export async function sendReminders(members, { gateway, log }) {
   let sent = 0
   for (const member of members) {
      try {
         await gateway.send(member.phone, `Hello ${member.name}, your ${member.class} class is tomorrow. Code ${member.code}`)
         sent++
      } catch {}
   }
   return { sent }
}
