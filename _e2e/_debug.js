const { chromium } = require("playwright-core");
const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 950 } });
  page.on("pageerror", e => console.log("PAGE_ERR", e.message));
  await page.goto("http://127.0.0.1:8899/index.html", { waitUntil: "load" });
  await page.waitForSelector("#orderPartyA option", { state: "attached" });

  await page.fill("#supInput", "浩瀚卓越");
  await page.waitForTimeout(300);
  console.log("A results:", await page.evaluate(() => {
    const b = document.getElementById("supResults");
    return { cls: b.className, n: b.children.length, html: b.innerHTML.slice(0, 120) };
  }));
  await page.click("#supResults .sr-item");
  await page.waitForTimeout(300);
  console.log("A picked:", await page.inputValue("#supInput"), "|", await page.textContent("#supName"));

  await page.fill("#supInput", "东睿科技");
  await page.waitForTimeout(600);
  console.log("B results:", await page.evaluate(() => {
    const b = document.getElementById("supResults");
    return { cls: b.className, n: b.children.length, html: b.innerHTML.slice(0, 160) };
  }));
  console.log("B input:", await page.inputValue("#supInput"));
  await page.screenshot({ path: "_e2e/debug-b.png", fullPage: true });
  await browser.close();
})().catch(e => { console.error("FAIL", e.message); process.exit(1); });
