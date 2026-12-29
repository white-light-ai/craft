// Needs Playwright and an installed Chrome: PLAYWRIGHT_FROM is a folder whose node_modules has it, see run.py. Measures the drawn distance, so any way of writing the CSS counts.
import { createRequire } from "node:module"
const { chromium } = createRequire(`${process.env.PLAYWRIGHT_FROM}/x.js`)("playwright-core")
const second = process.argv[3] === "second"
const browser = await chromium.launch({ channel: "chrome" })
const page = await browser.newPage({ viewport: { width: 900, height: 600 } })
await page.goto(`file://${process.argv[2]}/index.html`)
const at = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll("[data-at]")].map((bar) => {
   const tool = bar.querySelector(".tool"), icon = tool.querySelector(".icon").getBoundingClientRect(), label = tool.querySelector("span").getBoundingClientRect()
   return [bar.dataset.at, { gap: Math.round((label.left - icon.right) * 10) / 10, height: tool.getBoundingClientRect().height }]
})))
await browser.close()
const want = second ? { regular: 8, compact: 4, side: 6, reports: 8, "reports-wide": 8 } : { regular: 8, compact: 4, side: 6 }
const heights = { regular: 32, compact: 28, side: 28, reports: 28, "reports-wide": 32 }
const pass = Object.entries(want).every(([key, gap]) => at[key].gap === gap) && Object.entries(heights).every(([key, height]) => at[key].height === height)
console.log(JSON.stringify({ pass, at }))
