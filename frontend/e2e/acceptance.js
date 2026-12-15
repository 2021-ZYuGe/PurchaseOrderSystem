// 验收：甲方分组显示、未识别、自动预选、导出、换供应商重置（Vue 版页面）
const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const URL = process.env.SMOKE_URL || "http://127.0.0.1:8899/index.html";
const XY = "广州兴趣岛信息科技有限公司";
const PH = "广州普惠优品电子商贸有限公司";

const fails = [];
const ok = (cond, name, extra) => {
  console.log((cond ? "ok   " : "FAIL ") + name + (cond || extra == null ? "" : "  -> " + extra));
  if (!cond) fails.push(name);
};

const supplierCard = (page) => page.locator(".order-page .el-card", { hasText: "选择供应商" });
const productCard = (page) => page.locator(".order-page .el-card", { hasText: "选择产品" });

async function pickSupplier(page, keyword, exact) {
  const card = supplierCard(page);
  await card.locator(".el-select").click();
  await card.locator(".el-select input").fill(keyword);
  await page.waitForTimeout(800);
  await page.getByRole("option", { name: new RegExp(keyword) }).first().waitFor({ timeout: 10000 });
  if (exact) {
    await page.evaluate((name) => {
      const items = [...document.querySelectorAll(".el-select-dropdown__item")];
      const hit = items.find((el) => (el.querySelector("b")?.textContent || el.textContent || "").trim() === name);
      if (!hit) throw new Error("下拉里没有完全匹配的供应商: " + name);
      hit.click();
    }, exact);
  } else {
    await page.getByRole("option", { name: new RegExp(keyword) }).first().click();
  }
  await page.waitForTimeout(500);
}

async function addProduct(page, keyword, price = "52.2", qty = "10") {
  const card = productCard(page);
  await card.locator(".el-select").click();
  await card.locator(".el-select input").fill(keyword);
  await page.waitForTimeout(800);
  await page.getByRole("option", { name: new RegExp(keyword) }).first().click();
  await page.waitForTimeout(400);
  const row = page.locator(".items tbody tr").first();
  await row.locator("input").nth(0).fill(price);
  await row.locator("input").nth(1).fill(qty);
  await page.waitForTimeout(200);
}

async function choosePartyA(page, partyName) {
  await page.locator(".party-select").click();
  await page.waitForTimeout(300);
  await page.getByRole("option", { name: partyName, exact: true }).last().click();
  await page.waitForTimeout(300);
}

(async () => {
  fs.mkdirSync(path.join(__dirname, "out"), { recursive: true });
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 950 } });
  const errors = [];
  const dialogs = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("dialog", async (d) => {
    dialogs.push(d.message());
    await d.dismiss();
  });

  await page.goto(URL + "#/", { waitUntil: "load", timeout: 20000 });
  await page.waitForSelector(".order-page .el-card", { timeout: 10000 });
  await page.evaluate(() => {
    localStorage.removeItem("orderDraft_v1");
    localStorage.removeItem("orderPartyA");
  });
  await page.reload({ waitUntil: "load" });
  await page.waitForSelector(".order-page .el-card");
  await page.waitForTimeout(900);

  // 1. 两家甲方都有合同 -> 分行显示
  await pickSupplier(page, "浩瀚卓越");
  let box = (await page.locator(".contract-card").innerText()) || "";
  ok(box.includes(XY) && box.includes(PH), "1 分行显示两家甲方");
  ok(/共 \d+ 份历史合同/.test(box), "1 顶部总数仍在", box.slice(0, 60));

  // 2. 未识别分组
  await pickSupplier(page, "东睿科技", "东睿科技（珠海）有限公司");
  box = (await page.locator(".contract-card").innerText()) || "";
  ok(box.includes("未识别"), "2 未识别分组");

  // 3. 该供应商没有普惠合同 -> 提示日期留空（第 5 张卡出现后才能切换甲方）
  await addProduct(page, "支架");
  await choosePartyA(page, PH);
  box = (await page.locator(".contract-card").innerText()) || "";
  ok(box.includes("主合同日期将留空"), "3 无合同时提示留空", box.slice(0, 120));

  // 4. 只有普惠合同的供应商 -> 自动预选普惠
  await page.evaluate(() => {
    localStorage.removeItem("orderDraft_v1");
    localStorage.removeItem("orderPartyA");
  });
  await page.reload({ waitUntil: "load" });
  await page.waitForSelector(".order-page .el-card");
  await page.waitForTimeout(900);
  await pickSupplier(page, "畅想博通", "深圳市畅想博通科技有限公司");
  const picked = await page.evaluate(() => localStorage.getItem("orderPartyA"));
  box = (await page.locator(".contract-card").innerText()) || "";
  ok(picked === PH, "4 自动预选普惠", String(picked));
  ok(box.includes("已按历史合同自动选择"), "4 预选提示");
  ok(/该甲方 \d+ 份合同/.test(box), "4 分组份数提示", box.slice(0, 120));

  // 5. 导出：甲方名称与日期跟随所选甲方
  await addProduct(page, "支架");
  ok(await page.locator("#orderSummaryCard").isVisible(), "5 汇总区出现");
  ok((await page.locator(".context-bar").innerText()).includes("畅想博通"), "5 吸顶条显示当前供应商");
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: 20000 }),
    page.getByRole("button", { name: /导出订购清单/ }).click(),
  ]);
  const saved = path.join(__dirname, "out", "order-ph.docx");
  await download.saveAs(saved);
  ok(true, "5 导出文件已保存", path.basename(saved));

  // 6. 导出后换供应商 -> 静默清空，不弹窗
  const dlgBefore = dialogs.length;
  await pickSupplier(page, "东睿科技", "东睿科技（珠海）有限公司");
  const rows = await page.locator(".items tbody tr").count();
  ok(rows === 0, "6 产品行已清空", String(rows));
  ok(dialogs.length === dlgBefore, "6 未弹确认框");
  ok((await page.locator("#orderSummaryCard").count()) === 0, "6 汇总区已隐藏");

  // 7. 未导出但有内容时换供应商 -> 弹确认，取消后原样
  await addProduct(page, "支架");
  const dlgBefore2 = dialogs.length;
  const card = supplierCard(page);
  await card.locator(".el-select").click();
  await card.locator(".el-select input").fill("三茂");
  await page.waitForTimeout(700);
  await page.getByRole("option", { name: /三茂/ }).first().click();
  await page.waitForTimeout(500);
  ok(dialogs.length === dlgBefore2 + 1, "7 弹出了确认框", String(dialogs.length));
  ok((await page.locator(".context-bar").innerText()).includes("东睿科技"), "7 当前供应商未变");
  ok((await page.locator(".items tbody tr").count()) === 1, "7 产品行保留");
  ok(await page.locator("#orderSummaryCard").isVisible(), "7 汇总区仍显示");

  ok(errors.length === 0, "全程无 JS 报错", errors.join(" ; "));
  await page.screenshot({ path: path.join(__dirname, "out", "acceptance-final.png"), fullPage: true });
  await browser.close();
  console.log(fails.length ? "FAILED: " + fails.join(" | ") : "ALL PASS");
  process.exit(fails.length ? 1 : 0);
})().catch((e) => {
  console.error("FAIL", e.message);
  process.exit(1);
});
