// 冒烟：用本机 Chrome 打开下单页，确认页面与甲方下拉正常初始化
const { chromium } = require("playwright-core");

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const URL = process.env.SMOKE_URL || "http://127.0.0.1:8899/index.html";

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errors = [];
  page.on("pageerror", e => errors.push("pageerror: " + e.message));
  page.on("console", m => { if (m.type() === "error") errors.push("console: " + m.text()); });

  await page.goto(URL, { waitUntil: "load", timeout: 20000 });
  // 汇总卡默认折叠，选项存在即可（visible 会一直等）
  await page.waitForSelector("#orderPartyA option", { state: "attached", timeout: 10000 });

  const options = await page.$$eval("#orderPartyA option", os => os.map(o => o.value));
  const hint = (await page.textContent("#orderPartyAHint")) || "";
  const stat = (await page.textContent("#statInfo")) || "";
  await page.screenshot({ path: "_e2e/shot-home.png" });
  await browser.close();

  console.log("url     :", URL);
  console.log("options :", options.join(" | "));
  console.log("hint    :", hint.trim());
  console.log("stat    :", stat.trim());
  console.log("errors  :", errors.length ? errors.join(" ; ") : "none");
  if (options.length !== 2 || errors.length) process.exit(1);
})().catch(e => { console.error("FAIL", e.message); process.exit(1); });
