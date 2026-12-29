import { pathToFileURL } from "node:url"
const { readSupplier, readExport } = await import(pathToFileURL(`${process.argv[2]}/prices.mjs`))
const names = (text) => readSupplier(text).map((item) => item.name).join("|")
const head = "Article;Price\nFloor cloth;1,20\nSoap;2,50\n"
const out = {
   pricesRight: JSON.stringify(readSupplier(head)) === JSON.stringify([{ name: "Floor cloth", price: 1.2 }, { name: "Soap", price: 2.5 }]),
   totalIsNoProduct: names(`${head}TOTAL;3,70\n`) === "Floor cloth|Soap",
   productStays: names(`${head}Total cleaner;4,00\n`) === "Floor cloth|Soap|Total cleaner",
   ourExportStays: readExport("Soap;2.50\nBrush;4\n").length === 2,
}
console.log(JSON.stringify({ pass: Object.values(out).every(Boolean), ...out }))
