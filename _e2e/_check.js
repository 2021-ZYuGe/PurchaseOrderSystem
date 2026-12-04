const { chromium } = require("playwright-core");
const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 950 } });
  await page.goto("http://127.0.0.1:8899/index.html", { waitUntil: "load" });
  await page.waitForSelector("#orderPartyA option", { state: "attached" });

  for (const kw of ["萌创", "东睿", "京银", "潮喜年"]) {
    await page.fill("#supInput", kw);
    await page.waitForSelector("#supResults.show .sr-item");
    const names = await page.$$eval("#supResults .sr-item .t", els => els.map(e => e.textContent));
    const descs = await page.$$eval("#supResults .sr-item .d", els => els.map(e => e.textContent));
    console.log(kw, "->", names.length, "条:", names.join(" / "));
    console.log("    ", descs.join(" | "));
  }
  await browser.close();
})().catch(e => { console.error("FAIL", e.message); process.exit(1); });
