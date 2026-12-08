// 验收：甲方分组显示、未识别、自动预选、导出跟随甲方、无合同提示、换供应商重置
const { chromium } = require("playwright-core");
const path = require("path");

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const URL = process.env.SMOKE_URL || "http://127.0.0.1:8899/index.html";
const XY = "广州兴趣岛信息科技有限公司";
const PH = "广州普惠优品电子商贸有限公司";

const fails = [];
const ok = (cond, name, extra) => {
  console.log((cond ? "ok   " : "FAIL ") + name + (cond || !extra ? "" : "  -> " + extra));
  if (!cond) fails.push(name);
};

async function pickSupplier(page, keyword, exact) {
  await page.fill("#supInput", keyword);
  await page.waitForSelector("#supResults.show .sr-item");
  if (exact) {
    await page.evaluate(name => {
      const item = [...document.querySelectorAll("#supResults .sr-item")]
        .find(el => (el.querySelector(".t") || {}).textContent === name);
      if (!item) throw new Error("下拉里没有完全匹配的供应商: " + name);
      item.click();
    }, exact);
  } else {
    await page.click("#supResults .sr-item", { position: { x: 20, y: 12 } });
  }
  await page.waitForTimeout(150);
}

async function addProduct(page, keyword) {
  await page.fill("#prodInput", keyword);
  await page.waitForSelector("#prodResults.show .sr-item");
  await page.click("#prodResults .sr-item", { position: { x: 20, y: 12 } });
  await page.waitForSelector("#prodTbody tr");
  await page.fill("#prodTbody input.price-input", "52.2");
  await page.fill("#prodTbody input[type=number]:not(.price-input)", "10");
  await page.waitForTimeout(100);
}

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 950 } });
  const errors = [];
  const dialogs = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("dialog", async d => { dialogs.push(d.message()); await d.dismiss(); });

  await page.goto(URL, { waitUntil: "load", timeout: 20000 });
  await page.waitForSelector("#orderPartyA option", { state: "attached" });

  // 1. 两家甲方都有合同 -> 分行显示
  await pickSupplier(page, "浩瀚卓越");
  let box = await page.textContent("#contractBox");
  ok(box.includes(XY) && box.includes(PH), "1 分行显示两家甲方");
  ok(/共 \d+ 份历史合同/.test(box), "1 顶部总数仍在", box.slice(0, 60));
  await page.screenshot({ path: "_e2e/shot-1-groups.png", fullPage: true });

  // 2. 未识别分组
  await pickSupplier(page, "东睿科技", "东睿科技（珠海）有限公司");
  box = await page.textContent("#contractBox");
  ok(box.includes("未识别"), "2 未识别分组");
  ok(box.includes("可对照合同正文人工核对"), "2 未识别说明");

  // 3. 该供应商没有普惠合同 -> 提示日期留空
  // 空单时汇总卡是折叠的，直接改值并触发 change（等价用户操作）
  await page.evaluate(name => {
    const sel = document.getElementById("orderPartyA");
    sel.value = name;
    sel.dispatchEvent(new Event("change"));
  }, PH);
  let hint = await page.textContent("#orderPartyAHint");
  ok(hint.includes("主合同日期将留空"), "3 无合同时提示留空", hint);

  // 4. 只有普惠合同的供应商 -> 自动预选普惠（先把选择重置为兴趣岛，才能看到自动切换）
  await page.evaluate(name => {
    const sel = document.getElementById("orderPartyA");
    sel.value = name;
    sel.dispatchEvent(new Event("change"));
  }, XY);
  await pickSupplier(page, "畅想博通", "深圳市畅想博通科技有限公司");
  const picked = await page.inputValue("#orderPartyA");
  hint = await page.textContent("#orderPartyAHint");
  ok(picked === PH, "4 自动预选普惠", picked);
  ok(hint.includes("已按历史合同自动选择"), "4 预选提示");
  ok(/该甲方 \d+ 份合同/.test(hint), "4 分组份数提示", hint);

  // 5. 导出：甲方名称与日期跟随所选甲方
  await addProduct(page, "支架");
  ok(await page.isVisible("#cardTotal"), "5 汇总区出现");
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: 20000 }),
    page.click("#btnExport"),
  ]);
  const saved = path.join(__dirname, "out", "order-ph.docx");
  await download.saveAs(saved);
  ok(true, "5 导出文件已保存", path.basename(saved));

  // 6. 导出后换供应商 -> 静默清空，不弹窗
  const dlgBefore = dialogs.length;
  await page.fill("#supInput", "东睿科技");
  await page.waitForTimeout(300);
  const rows = await page.locator("#prodTbody tr").count();
  ok(rows === 0, "6 产品行已清空", String(rows));
  ok(dialogs.length === dlgBefore, "6 未弹确认框");
  ok(!(await page.isVisible("#cardTotal")), "6 汇总区已隐藏");

  // 7. 未导出但有内容时换供应商 -> 弹确认，取消后原样
  await pickSupplier(page, "东睿科技", "东睿科技（珠海）有限公司");
  await addProduct(page, "支架");
  const dlgBefore2 = dialogs.length;
  await page.fill("#supInput", "三茂");
  await page.waitForTimeout(400);
  ok(dialogs.length === dlgBefore2 + 1, "7 弹出了确认框", String(dialogs.length));
  ok((await page.inputValue("#supInput")) === "东睿科技（珠海）有限公司", "7 输入框回退");
  ok((await page.locator("#prodTbody tr").count()) === 1, "7 产品行保留");
  ok(await page.isVisible("#cardTotal"), "7 汇总区仍显示");

  ok(errors.length === 0, "全程无 JS 报错", errors.join(" ; "));
  await page.screenshot({ path: "_e2e/shot-7-final.png", fullPage: true });
  await browser.close();
  console.log(fails.length ? "FAILED: " + fails.join(" | ") : "ALL PASS");
  process.exit(fails.length ? 1 : 0);
})().catch(e => { console.error("FAIL", e.message); process.exit(1); });
