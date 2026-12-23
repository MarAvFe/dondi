// Log in and screenshot every dashboard page at phone and wide sizes: proof that the pages render in a real
// browser with no console error and no request that leaves this server (C-4).
// Usage: NODE_PATH=$(npm root -g) node tools/screenshot.mjs <base-url> <user> <password> <out-dir>
// The user must be staff: the list includes the "Personas" page. THEME=dark shoots the dark look (ACC-07).
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const [base = "http://127.0.0.1:8470", user = "beto", password, out = "."] = process.argv.slice(2);
const PAGES = [
  ["map", "/"], ["history", "/historial/"], ["places", "/lugares/"], ["alerts", "/alertas/"],
  ["shares", "/compartir/"], ["devices", "/telefonos/"], ["profile", "/perfil/"], ["reads", "/lecturas/"],
  ["tokens", "/tokens/"], ["people", "/personas/"],
];
const SIZES = [["phone", 390, 844, 2], ["wide", 1280, 800, 1]];
const browser = await chromium.launch();
const problems = [];
for (const [size, width, height, scale] of SIZES) {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
  if (process.env.THEME === "dark") await page.context().addCookies([{ name: "theme", value: "dark", url: base }]);
  page.on("console", (m) => m.type() === "error" && problems.push(`${size} console: ${m.text()}`));
  page.on("pageerror", (e) => problems.push(`${size} page: ${e.message}`));
  page.on("request", (r) => {
    const url = r.url();
    if (!url.startsWith(base) && !url.startsWith("blob:") && !url.startsWith("data:")) problems.push(`outside request: ${url}`);
  });
  page.on("response", (r) => { if (r.status() >= 400 && r.url().startsWith(base)) problems.push(`${size} HTTP ${r.status()}: ${r.url()}`); });
  await page.goto(`${base}/entrar/`);
  const tag = process.env.THEME === "dark" ? "-dark" : "";
  await page.screenshot({ path: `${out}/login-${size}${tag}.png` });
  await page.fill("input[name=username]", user);
  await page.fill("input[name=password]", password);
  await page.click("button[type=submit]");
  for (const [name, path] of PAGES) {
    await page.goto(base + path);
    await page.waitForTimeout(name === "map" || name === "history" || name === "places" ? 2500 : 300);
    await page.screenshot({ path: `${out}/${name}-${size}${tag}.png` });
  }
  await page.close();
}
await browser.close();
console.log(problems.length ? problems.join("\n") : "no console errors, no failed requests, no outside requests");
process.exit(problems.length ? 1 : 0);
