// What a page looks like, as text. For agents that cannot see, and for comparing before with after.
//
//   measure.mjs <address or html file> [--save NAME | --against NAME] [--width 1440,390] [--dark] [--in SELECTOR]
//               [--do "click:Send" --do "fill:Reason=Family function" --do "press:Escape" --do "wait:Sent"]
//               [--do "go:/orders"]          another page of the same site, for example after signing in
//               [--do "lose:POST /orders"]   the server does it, the answer never arrives (W-01)
//               [--do "fail:POST /orders"]   the server answers 500      [--do "slow:GET /list"]  answers after 3 seconds
//               [--shot FILE.png]            a picture for a person. Never commit one that shows real people
//
// It takes Playwright from PLAYWRIGHT_FROM or from the project. Without a browser of
// its own it uses the Chrome that is installed, with an empty profile.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { createRequire } from "node:module"
import { dirname, join, resolve } from "node:path"

const args = process.argv.slice(2)
const all = (name) => args.flatMap((value, index) => (args[index - 1] === `--${name}` ? [value] : []))
const one = (name, otherwise) => all(name)[0] ?? otherwise
const target = args[0]
if (!target || target.startsWith("--")) throw new Error("Give an address or an html file first")
const give = (why) => {
   console.error(`${why} Do not build a way around it. The owner installs it once (\`npm install -D playwright\` in the project, or anywhere else with PLAYWRIGHT_FROM set to that folder), or sets \`measure\` in project.json. Until then the look is NOT checked: write that down.`)
   process.exit(3)
}
const load = () => {
   for (const from of [process.env.PLAYWRIGHT_FROM, process.cwd()].filter(Boolean))
      for (const name of ["playwright", "@playwright/test", "playwright-core"])
         try { return createRequire(resolve(from, "x.js"))(name) } catch {}
   give("Playwright was not found.")
}
const { chromium } = load()
const store = join(dirname(new URL(import.meta.url).pathname), "measures")
const address = existsSync(target) ? `file://${resolve(target)}` : target

/** Runs in the page. Only what is drawn counts, not what the style sheet says. */
function read(scope) {
   const root = document.querySelector(scope) ?? document.body
   const round = (value) => Math.round(value * 10) / 10
   const seen = (node) => { const box = node.getBoundingClientRect(), style = getComputedStyle(node); return box.width > 0 && box.height > 0 && style.visibility !== "hidden" && style.opacity !== "0" }
   const named = (node) => (node.getAttribute("aria-label") || (node.getAttribute("aria-labelledby") ?? "").split(" ").map((id) => document.getElementById(id)?.textContent ?? "").join(" ").trim() || node.labels?.[0]?.textContent || node.getAttribute("alt") || node.innerText || node.getAttribute("placeholder") || node.getAttribute("title") || "").trim().replace(/\s+/g, " ").slice(0, 60)
   const numbers = (text) => (text.match(/[\d.]+/g) ?? []).map(Number)
   const canvas = document.createElement("canvas").getContext("2d", { willReadFrequently: true })
   const rgb = (text) => { canvas.clearRect(0, 0, 1, 1); canvas.fillStyle = text; canvas.fillRect(0, 0, 1, 1); const [r, g, b, a] = canvas.getImageData(0, 0, 1, 1).data; return [r, g, b, a / 255] }
   const light = ([r, g, b]) => { const part = (value) => { const v = value / 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }; return 0.2126 * part(r) + 0.7152 * part(g) + 0.0722 * part(b) }
   const behind = (node) => { for (let at = node; at; at = at.parentElement) { const style = getComputedStyle(at); if (style.backgroundImage !== "none") return null; const colour = rgb(style.backgroundColor); if (colour[3] > 0.95) return colour } return [255, 255, 255, 1] }
   const path = (node) => { const parts = []; for (let at = node; at && at !== root && parts.length < 4; at = at.parentElement) { const same = [...(at.parentElement?.children ?? [])].filter((other) => other.tagName === at.tagName); parts.unshift(at.dataset.at ? `[${at.dataset.at}]` : at.id ? `#${at.id}` : at.tagName.toLowerCase() + (same.length > 1 ? `:${same.indexOf(at) + 1}` : "")) } return parts.join(">") }
   const lines = [], wrong = []
   const press = "a[href],button,input,select,textarea,summary,[role=button],[role=tab],[role=switch],[role=menuitem],[role=checkbox]"
   for (const node of root.querySelectorAll(`${press},h1,h2,h3,h4,p,li,td,th,label,span,svg,img,[data-at],[role=alert],[role=status]`)) {
      if (!seen(node) || node.parentElement?.closest("svg")) continue
      const own = [...node.childNodes].some((child) => child.nodeType === 3 && child.textContent.trim())
      const pressed = node.matches(press), picture = node.matches("svg,img"), marked = node.matches("[data-at],[role=alert],[role=status]")
      if (!own && !pressed && !picture && !marked) continue
      const box = node.getBoundingClientRect(), style = getComputedStyle(node), where = path(node), name = picture ? named(node).slice(0, 20) : named(node)
      const before = node.previousElementSibling && seen(node.previousElementSibling) ? node.previousElementSibling.getBoundingClientRect() : null
      const gap = !before ? "" : before.right <= box.left + 0.5 ? ` ${round(box.left - before.right)} right of the one before` : before.bottom <= box.top + 0.5 ? ` ${round(box.top - before.bottom)} below the one before` : ""
      lines.push([where, `${name ? `"${name}" ` : ""}at ${round(box.left)},${round(box.top)} size ${round(box.width)}x${round(box.height)}${own ? ` text ${style.fontSize}/${style.fontWeight}` : ""}${gap}`])
      if (pressed && !name) wrong.push(`${where} can be pressed but has no name`)
      if (pressed && !node.disabled && Math.min(box.width, box.height) < 24 && style.display !== "inline" && !node.closest("label")) wrong.push(`${where} "${name}" is only ${round(box.width)}x${round(box.height)}, smaller than 24x24`)
      if (own && /hidden|clip/.test(style.overflowX + style.overflowY) && (node.scrollWidth > node.clientWidth + 1 || node.scrollHeight > node.clientHeight + 1)) wrong.push(`${where} "${name}" is cut off${style.textOverflow === "ellipsis" ? " with dots, so the whole text must be reachable" : ""}`)
      if (box.right > innerWidth + 1 && !node.closest("[data-scrolls]") && ![...function* () { for (let at = node.parentElement; at; at = at.parentElement) yield at }()].some((at) => /auto|scroll|hidden/.test(getComputedStyle(at).overflowX) && at !== document.documentElement && at !== document.body)) wrong.push(`${where} "${name}" reaches past the right edge`)
      if (own && !node.disabled) {
         const ground = behind(node), ink = rgb(style.color)
         if (ground && ink[3] > 0.5) { const [high, low] = [light(ink), light(ground)].sort((a, b) => b - a), contrast = (high + 0.05) / (low + 0.05), large = numbers(style.fontSize)[0] >= 24; if (contrast < (large ? 3 : 4.5)) wrong.push(`${where} "${name}" has contrast ${contrast.toFixed(1)}, needs ${large ? 3 : 4.5}`) }
      }
   }
   const said = [...document.querySelectorAll("[role=alert],[role=status],[aria-live]")].filter(seen).map((node) => node.innerText.trim()).filter(Boolean)
   return { lines, wrong: [...new Set(wrong)], said, sideways: document.documentElement.scrollWidth > innerWidth + 1 }
}

const result = {}
let browser
for (const channel of [undefined, "chrome", "msedge"]) browser ??= await chromium.launch({ channel, args: ["--disable-dev-shm-usage"] }).catch(() => undefined)
if (!browser) give("No browser could be started.")
for (const width of one("width", "1440,390").split(",").map(Number)) {
   const context = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, colorScheme: args.includes("--dark") ? "dark" : "light", reducedMotion: "reduce", hasTouch: width < 600 })
   const page = await context.newPage()
   page.setDefaultTimeout(10_000)
   const did = []
   await page.goto(address)
   await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => did.push("the page never became quiet"))
   await page.evaluate(() => document.fonts.ready)
   for (const step of all("do")) {
      const [kind, ...rest] = step.split(":"), what = rest.join(":")
      try {
         if (["lose", "fail", "slow"].includes(kind)) {
            const [method, part] = what.split(" ")
            let open = true
            await page.route((url) => url.href.includes(part), async (route) => {
               if (route.request().method() !== method || !open) return route.continue()
               open = kind === "slow"
               if (kind === "fail") return route.fulfill({ status: 500, body: "{}" })
               const answer = await route.fetch()
               if (kind === "slow") { await new Promise((done) => setTimeout(done, 3000)); return route.fulfill({ response: answer }) }
               did.push(`the server answered ${answer.status()} to ${what}, and the answer was dropped`)
               await route.abort("connectionreset")
            })
         } else if (kind === "click") await page.getByRole("button", { name: what }).or(page.getByRole("link", { name: what })).or(page.getByRole("tab", { name: what })).first().click()
         else if (kind === "fill") await page.getByLabel(what.split("=")[0]).first().fill(what.slice(what.indexOf("=") + 1))
         else if (kind === "press") await page.keyboard.press(what)
         else if (kind === "go") { await page.goto(new URL(what, page.url()).href); await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => did.push("the page never became quiet")) }
         else if (kind === "wait") await page.getByText(what).first().waitFor()
         else throw new Error(`unknown step ${kind}`)
         did.push(`${step}: done`)
      } catch (error) { did.push(`${step}: FAILED, ${error.message.split("\n")[0]}`) }
   }
   if (all("do").length) await page.waitForTimeout(600)
   result[width] = { did, ...(await page.evaluate(read, one("in", "body"))) }
   if (one("shot")) await page.screenshot({ path: one("shot").replace(/(\.png)?$/, `-${width}.png`), fullPage: true })
   await context.close()
}
await browser.close()

const file = (name) => join(store, `${name.replace(/[^\w-]/g, "-")}.json`)
if (one("save")) { mkdirSync(store, { recursive: true }); writeFileSync(file(one("save")), JSON.stringify(result, null, 1)) }
let failed = false
for (const [width, now] of Object.entries(result)) {
   console.log(`\n== ${width} wide${args.includes("--dark") ? ", dark" : ""}`)
   for (const line of now.did) { console.log(`  did   ${line}`); failed ||= line.includes("FAILED") }
   for (const line of now.said) console.log(`  says  ${line.replace(/\s+/g, " ")}`)
   if (now.sideways) now.wrong.unshift("the page scrolls sideways")
   for (const line of now.wrong) console.log(`  wrong ${line}`)
   if (one("against")) {
      const before = new Map(JSON.parse(readFileSync(file(one("against")), "utf8"))[width]?.lines ?? []), after = new Map(now.lines)
      const changed = [...new Set([...before.keys(), ...after.keys()])].filter((key) => before.get(key) !== after.get(key))
      console.log(`  ${changed.length} of ${after.size} things changed since "${one("against")}"`)
      for (const key of changed.slice(0, 60)) console.log(`  ${key}\n     was ${before.get(key) ?? "not there"}\n     now ${after.get(key) ?? "gone"}`)
   } else for (const [where, text] of now.lines.slice(0, 80)) console.log(`  ${where}  ${text}`)
}
console.log(`\nMeasured, not looked at. Whether it is the right design, whether colours fit and whether pictures are right needs a person.${one("save") ? ` Saved as "${one("save")}".` : ""}`)
process.exit(failed ? 1 : 0)
