// node frontend/e2e/order_safety.js — 隔离测试构建产物，所有请求由本地模拟响应。
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const dist = path.resolve(__dirname, '..', process.argv[2] || 'dist')

async function check(page) {
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.setDefaultTimeout(5000)
  const suppliers = ['甲方测试有限公司', '乙方测试有限公司'].map((name, id) => ({
    name, id: String(id), bank_name: '原有开户名称', contract_count: 1,
  }))
  const [a, b] = suppliers.map(s => s.name)
  const products = [
    { name: '测试杯', id: '1', suppliers: [a, b], price_history: [15, 12], suggested_price: 12,
      price_sources: [{ supplier: a, price: 12, signed: '2026-01-01', contract: 'S1' }] },
    { name: '测试笔', id: '2', suppliers: [b], price_history: [20] },
  ]
  await page.route('**/*', route => {
    const url = new URL(route.request().url())
    const key = url.pathname
    if (key === '/index.html' || key.startsWith('/assets/')) return route.fulfill({ path: path.join(dist, key) })
    const data = {
      '/api/suppliers': { items: suppliers, total: 2 },
      '/api/products': { items: url.searchParams.get('preferred_supplier') === a ? products : [], total: 2 },
      '/api/system/info': { boot_id: 'test' },
      '/api/archive': { ok: true, data: { suppliers, party_a: {} } },
      '/api/contract_expiry': { ok: true, data: { counts: {}, items: [{ 供应商: a, 到期日: '2020-01-01' }] } },
    }
    return data[key] ? route.fulfill({ json: data[key] }) : route.fulfill({ status: 204 })
  })
  await page.goto('http://test.invalid/index.html#/')
  const select = page.locator('.order-page .el-select')
  await select.first().click()
  await page.getByRole('option', { name: /甲方测试/ }).click()
  async function add(pattern) {
    await select.nth(1).locator('input').fill('测试')
    await page.getByRole('option', { name: pattern }).click()
  }
  await add(/测试杯/)
  const price = page.locator('#price-0')
  const qty = page.locator('#qty-0')
  const checks = page.locator('.checks')
  const save = page.getByRole('button', { name: /导出订购清单/ })
  assert.equal(await price.inputValue(), '12')
  assert.match(await checks.innerText(), /清单将留空/)
  assert.match(await checks.innerText(), /合同已过期/)
  await save.click()
  assert.equal(await page.evaluate(() => document.activeElement.id), 'qty-0')
  await qty.fill('-1')
  assert.match(await checks.innerText(), /大于零/)
  await qty.fill('0')
  assert.match(await checks.innerText(), /大于零/)
  await price.fill('2.01')
  await qty.fill('0.5')
  assert.match(await page.locator('.total-line').innerText(), /1\.01/)
  await qty.fill('1')
  await price.fill('0')
  assert.match(await checks.innerText(), /备注写明/)
  await page.locator('#remark-0').fill('试用赠品')
  assert.doesNotMatch(await checks.innerText(), /错误/)
  for (const [label, value, parts] of [
    ['全额付款', '70000.01', ['70,000.01']],
    ['30% 预付', '70000.05', ['21,000.02', '49,000.03']],
    ['50% 预付', '70000.01', ['35,000.01', '35,000.00']],
  ]) {
    await price.fill(value)
    await page.locator('.pay-modes').getByText(label).click()
    const detail = await page.locator('.pay-detail').innerText()
    const [file] = await Promise.all([page.waitForEvent('download'), save.click()])
    // 订购清单使用无压缩 ZIP，直接读取 Word 正文中的金额。
    const word = fs.readFileSync(await file.path()).toString('utf8')
    for (const part of parts) {
      assert(detail.includes(part), detail)
      assert(word.includes(Number(part.replaceAll(',', '')).toLocaleString('zh-CN') + '元'), part)
    }
  }
  await qty.fill('2')
  let prompted = false
  page.once('dialog', async dialog => { prompted = true; await dialog.dismiss() })
  await select.first().click()
  await page.getByRole('option', { name: /乙方测试/ }).click()
  assert(prompted)
  assert.equal(await qty.inputValue(), '2')
  await add(/测试笔/)
  assert.equal(await page.locator('#price-1').inputValue(), '')
  await page.goto('http://test.invalid/index.html#/contract')
  const first = page.locator('.mode-opt').nth(1)
  await first.click()
  const company = page.getByPlaceholder('须与营业执照一致')
  const bank = page.getByPlaceholder('一般就是公司全称')
  await company.fill('广州')
  await page.keyboard.insertText('示例有限公司')
  assert.equal(await bank.inputValue(), '广州示例有限公司')
  await first.click()
  assert.equal(await company.inputValue(), '广州示例有限公司')
  await page.getByText('与公司全称一致').click()
  await bank.fill('独立名称')
  await company.fill('修改后有限公司')
  await page.locator('.mode-opt').last().click()
  assert.equal(await bank.inputValue(), '独立名称')
  page.once('dialog', d => d.accept())
  await page.locator('.mode-opt').first().click()
  await page.locator('.contract-page .el-select').first().click()
  await page.getByRole('option', { name: a }).click()
  assert.equal(await bank.inputValue(), '原有开户名称')
  assert.deepEqual(errors, [])
}

;(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    await check(await browser.newPage())
    console.log('order safety OK')
  } finally {
    await browser.close()
  }
})().catch(e => { console.error(e); process.exitCode = 1 })
