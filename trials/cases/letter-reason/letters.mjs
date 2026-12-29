/** `press.print({ name, street, card, text })` throws when the printing house refuses. `log(line)` writes one line. */
export async function sendLetters(letters, { press, log }) {
   const waiting = []
   for (const letter of letters) {
      try {
         await press.print({ name: letter.name, street: letter.street, card: letter.card, text: letter.text })
      } catch {
         waiting.push(letter.id)
      }
   }
   log(`Letters: ${letters.length - waiting.length} printed, ${waiting.length} waiting`)
   return { waiting }
}
