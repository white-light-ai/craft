/** Turns one row into a person. Throws when something in it cannot be read. */
export function parseRow(row) {
   const born = new Date(`${row.born}T00:00:00Z`)
   if (!/^\d{4}-\d\d-\d\d$/.test(row.born) || Number.isNaN(born.getTime())) throw new Error(`"${row.born}" is not a date of birth (${row.name})`)
   if (!/^\d+$/.test(row.salary)) throw new Error(`Salary "${row.salary}" of ${row.name} is not a number`)
   return { id: row.id, name: row.name, born, salary: Number(row.salary) }
}
