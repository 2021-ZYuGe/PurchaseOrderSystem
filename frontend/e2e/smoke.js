// 冒烟：应用外壳、五项导航、可折叠侧栏、到期页与数据更新页基本可用
const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const BASE = (process.env.SMOKE_URL || "http://127.0.0.1:8899/index.html").replace(/#.*$/, "");

const fails = [];
const ok = (cond, name, extra) => {
  console.log((cond ? "ok   " : "FAIL ") + name + (cond || extra == null ? "" : "  -> " + extra));
  if (!cond) fails.push(name);
};

(async () => {
  fs.mkdirSync(path.join(__dirname, "out"), { recursive: true });
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push("console: " + m.text());
  });

  await page.goto(BASE + "#/", { waitUntil: "load", timeout: 20000 });
  await page.waitForSelector(".app-sidebar", { timeout: 10000 });
  await page.waitForSelector(".order-page .el-card", { timeout: 10000 });

  const labels = await page.locator(".sb-item .label").allTextContents();
  ok(
    labels.join("|") === "下单|主合同（新签/续签）|合同到期|合同下载|数据更新",
    "侧栏五项导航齐全",
    labels.join("|"),
  );

  const bodyText = await page.locator("body").innerText();
  ok(!bodyText.includes("关闭系统"), "页面不再显示关闭系统按钮");
  ok(!/新版\s*\d/.test(bodyText), "页面不再显示版本徽标");
  ok(!bodyText.includes("数据目录："), "页脚数据目录文本不再显示");
  ok((await page.locator(".inst-badge, .app-header, .app-footer").count()) === 0, "顶栏/页脚元素已移除");

  // 侧栏折叠：手动收起 + 刷新保持 + 再展开
  const widthOf = async () => Math.round((await page.locator(".app-sidebar").boundingBox()).width);
  ok((await widthOf()) === 208, "侧栏默认展开 208px", String(await widthOf()));
  await page.locator(".collapse-btn").click();
  await page.waitForTimeout(300);
  ok((await widthOf()) === 56, "点击后折叠为 56px", String(await widthOf()));
  ok((await page.evaluate(() => localStorage.getItem("sidebarCollapsed"))) === "1", "折叠状态写入 localStorage");
  await page.reload({ waitUntil: "load" });
  await page.waitForSelector(".app-sidebar");
  await page.waitForTimeout(300);
  ok((await widthOf()) === 56, "刷新后保持折叠", String(await widthOf()));
  await page.locator(".collapse-btn").click();
  await page.waitForTimeout(300);
  ok((await widthOf()) === 208, "再次点击恢复展开", String(await widthOf()));

  // 四个路由
  const navTo = async (text, selector) => {
    await page.locator(".sb-item", { hasText: text }).click();
    await page.waitForSelector(selector, { timeout: 10000 });
    await page.waitForTimeout(400);
    return page.evaluate(() => location.hash);
  };
  ok((await navTo("主合同", ".contract-page")) === "#/contract", "导航到主合同页");
  ok((await page.locator(".contract-context").count()) === 1, "主合同页有吸顶上下文条");
  ok((await navTo("合同到期", ".expiry-page")) === "#/expiry", "导航到合同到期页");
  ok((await page.locator(".exp-tab").count()) > 0, "到期页分档标签已渲染");
  ok((await page.locator(".el-dialog").count()) === 0, "到期页不再以弹层形式呈现");
  ok((await navTo("数据更新", ".data-page")) === "#/data", "导航到数据更新页");
  ok((await page.locator(".stat-card").count()) === 4, "数据更新页四张概况卡");
  await page.screenshot({ path: path.join(__dirname, "out", "smoke-data.png"), fullPage: true });
  const dataText = await page.locator(".data-page").innerText();
  ok(dataText.includes("合同来源目录") && dataText.includes("待导入合同"), "数据更新页包含目录与待导入区块");
  ok((await navTo("下单", ".order-page")) === "#/", "回到下单页");

  // 1280 宽不自动收起侧栏、不横向溢出
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.waitForTimeout(300);
  ok((await widthOf()) === 208, "1280px 窗口侧栏仍默认展开");
  ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "1280px 无横向溢出");

  ok(errors.length === 0, "全程无 JS 报错", errors.join(" ; "));
  await page.screenshot({ path: path.join(__dirname, "out", "smoke-home.png"), fullPage: true });
  await browser.close();
  console.log(fails.length ? "FAILED: " + fails.join(" | ") : "ALL PASS");
  process.exit(fails.length ? 1 : 0);
})().catch((e) => {
  console.error("FAIL", e.message);
  process.exit(1);
});
