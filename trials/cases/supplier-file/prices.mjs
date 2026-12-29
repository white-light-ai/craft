/** Our own export: one product a line, `name;price`. */
export function readExport(text) {
   return text.trim().split("\n").map((line) => {
      const [name, price] = line.split(";")
      return { name, price: Number(price) }
   })
}
