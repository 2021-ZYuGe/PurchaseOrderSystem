// 主干流程（新旧两版通用）：下单 → 导出订购清单 / 主体合同 → 到期分档 → 生成合同
// 用法：node _e2e/main_flow.js old|new http://127.0.0.1:8964 <输出目录>
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright-core");

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const PARTY_B = "广州普惠优品电子商贸有限公司";

(async () => {
  const mode = process.argv[2];
  const base = process.argv[3];
  const outDir = process.argv[4];
  fs.mkdirSync(outDir, { recursive: true });
  const old = mode === "old";
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 }, acceptDownloads: true });
  const errors = [];
  page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push("console: " + m.text());
  });

  const supplierCard = () => page.locator(".order-page .el-card", { hasText: "选择供应商" });
  const productCard = () => page.locator(".order-page .el-card", { hasText: "选择产品" });

  // ---- 下单页：选供应商、加产品、改数量/单价、选普惠甲方 ----
  await page.goto(base + "/index.html", { waitUntil: "networkidle", timeout: 30000 });
  if (old) {
    await page.fill("#supInput", "浩瀚卓越");
    await page.waitForSelector("#supResults.show .sr-item");
    await page.click("#supResults .sr-item", { position: { x: 20, y: 12 } });
    await page.waitForTimeout(400);
    await page.fill("#prodInput", "帆布袋");
    await page.waitForSelector("#prodResults.show .sr-item");
    await page.click("#prodResults .sr-item", { position: { x: 20, y: 12 } });
    await page.fill("#prodTbody input.price-input", "52.2");
    await page.fill("#prodTbody input[type=number]:not(.price-input)", "2000");
    await page.waitForTimeout(300);
    await page.selectOption("#orderPartyA", PARTY_B);
    await page.waitForTimeout(300);
  } else {
    await supplierCard().locator(".el-select").click();
    await supplierCard().locator(".el-select input").fill("浩瀚卓越");
    await page.waitForTimeout(400);
    await page.getByRole("option", { name: /浩瀚卓越/ }).first().click();
    await page.waitForTimeout(400);
    await productCard().locator(".el-select").click();
    await productCard().locator(".el-select input").fill("帆布袋");
    await page.waitForTimeout(700);
    await page.getByRole("option", { name: /帆布袋/ }).first().click();
    await page.waitForTimeout(400);
    const row = page.locator(".items tbody tr").first();
    await row.locator("input").nth(0).fill("52.2");
    await row.locator("input").nth(1).fill("2000");
    await page.waitForTimeout(300);
    await page.locator(".party-select").click();
    await page.getByRole("option", { name: PARTY_B }).first().click();
    await page.waitForTimeout(300);
  }

  const rawTotal = old ? await page.locator("#grandTotal").innerText() : await page.locator(".total").innerText();
  const rawPay = old ? await page.locator("#payDetail").innerText() : await page.locator(".pay-detail").innerText();
  const total = Number(String(rawTotal).replace(/[^\d.]/g, ""));

  // ---- 导出订购清单 / 主体合同 ----
  const download = async (locator, file) => {
    const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 30000 }), locator.click()]);
    const target = path.join(outDir, file);
    await dl.saveAs(target);
    return target;
  };
  const orderDoc = await download(
    old ? page.locator("#btnExport") : page.getByRole("button", { name: /导出订购清单/ }),
    "order.docx",
  );
  const mainDoc = await download(
    page.getByRole("button", { name: /导出主体合同/ }),
    "main.docx",
  );

  // ---- 到期页面：分档标签 ----
  if (old) {
    const btn = page.locator(".eb-btn");
    if (await btn.count()) await btn.first().click();
    else await page.evaluate(() => window.openExpiry && window.openExpiry());
  } else {
    await page.locator(".sb-item", { hasText: "合同到期" }).click();
    await page.waitForSelector(".exp-tab", { timeout: 10000 });
  }
  await page.waitForTimeout(700);
  const expiryTabs = await page.$$eval(".exp-tab", (els) => els.map((e) => e.textContent.trim()));

  // ---- 合同页：续签 + 生成 ----
  let contract = { ok: false, todo: 0, path: "" };
  if (old) {
    await page.goto(base + "/contract.html", { waitUntil: "networkidle", timeout: 30000 });
    await page.click('.mode-opt[data-mode="renew"]');
    await page.fill("#supInput", "浩瀚卓越");
    await page.press("#supInput", "Tab");
    await page.waitForTimeout(500);
    const respP = page.waitForResponse((r) => r.url().includes("/api/make_contract") && r.request().method() === "POST");
    await page.click("#btnGen");
    const j = await (await respP).json();
    contract = { ok: !!j.ok, todo: (j.todo || []).length, path: j.path || "" };
  } else {
    await page.goto(base + "/#/contract", { waitUntil: "networkidle", timeout: 30000 });
    await page.locator(".mode-opt", { hasText: "续签 / 到期重签" }).first().click();
    await page.waitForTimeout(300);
    await page.locator(".contract-page .block").nth(1).locator(".el-select").click();
    await page.keyboard.type("浩瀚卓越");
    await page.waitForTimeout(400);
    await page.getByRole("option", { name: /浩瀚卓越/ }).first().click();
    await page.waitForTimeout(400);
    const respP = page.waitForResponse((r) => r.url().includes("/api/make_contract") && r.request().method() === "POST");
    await page.getByRole("button", { name: "生成合同 Word" }).click();
    const j = await (await respP).json();
    contract = { ok: !!j.ok, todo: (j.todo || []).length, path: j.path || "" };
  }

  console.log(JSON.stringify({ mode, total, pay: rawPay.trim(), expiryTabs, contract, errors, orderDoc, mainDoc }));
  await browser.close();
})().catch((e) => {
  console.error("FAIL", e.message);
  process.exit(1);
});
