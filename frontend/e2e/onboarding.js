// node frontend/e2e/onboarding.js — 首次配置向导隔离测试（构建产物 + 本地模拟接口，不碰真实数据）
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const path = require('node:path')

const dist = path.resolve(__dirname, '..', process.argv[2] || 'dist')
const MAC_PATH = '/Users/tester/合同下载'
const OLD_PATH = 'C:\\Users\\PC\\Desktop\\合同下载'

function makeState(overrides = {}) {
  return {
    sources: [],
    unavailable: [],
    pendingCount: 0,
    contracts: 0,
    syncState: 'idle',
    syncPolls: 0,
    currentBatch: 0,
    syncCalls: 0,
    failFirstSync: false,
    saveCalls: 0,
    errors: [],
    ...overrides,
  }
}

function installMock(page, state) {
  let syncPolls = 0
  page.on('pageerror', e => {
    state.errors.push('pageerror: ' + e.message)
  })
  return page.route('**/*', route => {
    const url = new URL(route.request().url())
    const key = url.pathname
    if (key === '/index.html' || key.startsWith('/assets/')) {
      return route.fulfill({ path: path.join(dist, key) })
    }
    if (key === '/api/contract_status') {
      const configured = state.sources.length > 0
      return route.fulfill({
        json: {
          ok: true,
          data: {
            freshness: { 合同记录: state.contracts, 数据更新时间: '2026-01-01' },
            pending: {
              未配置: !configured,
              已配置: configured,
              不可用目录: state.unavailable,
              已检查目录: state.sources.filter(s => !state.unavailable.includes(s)),
              待导入数量: state.pendingCount,
              待导入样例: state.pendingCount > 0 ? ['S26000001_测试合同.docx'] : [],
              检查时间: '2026-01-01 10:00:00',
            },
          },
        },
      })
    }
    if (key === '/api/settings/contract-sources') {
      if (route.request().method() === 'PUT') {
        const body = JSON.parse(route.request().postData() || '{}')
        const sources = Array.isArray(body.sources) ? body.sources : []
        state.saveCalls += 1
        const errors = []
        sources.forEach((s, i) => {
          if (!s.startsWith('/') || s.includes('不存在')) {
            errors.push({ index: i, reason: 'not_found', message: '目录不存在或不可访问' })
          }
        })
        if (errors.length || !sources.length) {
          return route.fulfill({
            status: 400,
            json: {
              code: 'invalid_contract_sources',
              message: '合同来源目录校验未通过，请检查标出的目录',
              detail: { errors },
            },
          })
        }
        state.sources = sources
        state.unavailable = []
        state.pendingCount = 501
        state.syncState = 'idle'
        state.syncPolls = 0
        syncPolls = 0
        return route.fulfill({ json: { configured: true, sources: state.sources } })
      }
      return route.fulfill({
        json: { configured: state.sources.length > 0, sources: state.sources },
      })
    }
    if (key === '/api/settings/contract-sources/pick-directory') {
      return route.fulfill({ json: { path: MAC_PATH } })
    }
    if (key === '/api/sync_contracts') {
      state.syncCalls += 1
      if (state.failFirstSync && state.syncCalls === 1) {
        return route.fulfill({ json: { ok: false, error: '模拟导入失败' } })
      }
      state.currentBatch = Math.min(state.pendingCount, 500)
      state.syncState = 'running'
      syncPolls = 0
      return route.fulfill({ json: { ok: true, total: state.currentBatch } })
    }
    if (key === '/api/sync_status') {
      if (state.syncState === 'running') {
        syncPolls += 1
        if (syncPolls < 1) {
          return route.fulfill({ json: { ok: true, data: { state: 'running', message: '正在解析合同…' } } })
        }
        state.pendingCount = Math.max(0, state.pendingCount - state.currentBatch)
        state.contracts += state.currentBatch
        state.syncState = 'done'
        return route.fulfill({
          json: {
            ok: true,
            data: { state: 'done', message: `导入 ${state.currentBatch} 份成功` },
          },
        })
      }
      return route.fulfill({ json: { ok: true, data: { state: state.syncState, message: '' } } })
    }
    if (key === '/api/products') {
      return route.fulfill({ json: { items: [], total: state.contracts } })
    }
    if (key === '/api/suppliers') {
      return route.fulfill({ json: { items: [], total: 0 } })
    }
    if (key === '/api/contract_expiry') {
      return route.fulfill({ json: { ok: true, data: { counts: {}, items: [] } } })
    }
    if (key === '/api/system/info') {
      return route.fulfill({ json: { boot_id: 'test', data_dir: '/tmp/data' } })
    }
    if (key === '/__alive' || key === '/__bye') {
      return route.fulfill({ status: 204 })
    }
    return route.fulfill({ status: 204 })
  })
}

const dialog = page => page.locator('.el-dialog').filter({ hasText: '设置本机合同目录' }).or(
  page.locator('.el-dialog').filter({ hasText: '导入合同' }),
)

async function scenarioUnconfigured(browser) {
  const state = makeState()
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
  await page.setDefaultTimeout(8000)
  await installMock(page, state)
  await page.goto('http://test.invalid/index.html#/')

  // 1. 未配置：自动弹出向导
  const dlg = dialog(page)
  await dlg.waitFor({ state: 'visible' })
  assert.match(await dlg.innerText(), /设置本机合同目录/)
  assert.match(await dlg.innerText(), /请选择本机存放合同文件的文件夹/)
  assert.match(await dlg.innerText(), /本机数据库为空/)

  // 2. 稍后再说：本次页面会话不再自动弹，但刷新后按当前状态重新弹
  await dlg.getByRole('button', { name: '稍后再说' }).click()
  await dlg.waitFor({ state: 'hidden' })
  await page.waitForTimeout(300)
  assert.equal(await page.locator('.el-dialog:visible').count(), 0, '稍后再说后本页会话内不再自动弹')

  await page.reload()
  await dlg.waitFor({ state: 'visible' })
  await dlg.getByRole('button', { name: '稍后再说' }).click()
  await dlg.waitFor({ state: 'hidden' })

  // 3. 数据更新页手动入口打开向导
  await page.locator('.sb-item', { hasText: '数据更新' }).click()
  await page.waitForSelector('.data-page')
  const reopen = page.getByRole('button', { name: '打开设置向导' })
  await reopen.waitFor({ state: 'visible' })
  await reopen.click()
  await dlg.waitFor({ state: 'visible' })

  // 4. 添加目录：校验失败显示行错误；改正后保存并自动导入（两批：500 + 1）
  await dlg.getByRole('button', { name: '添加目录' }).click()
  const input = dlg.locator('.dir-row input').first()
  await input.fill('/不存在/合同')
  await dlg.getByRole('button', { name: '保存并导入' }).click()
  await dlg.locator('.row-error').waitFor({ state: 'visible' })
  assert.match(await dlg.locator('.row-error').innerText(), /目录不存在或不可访问/)

  await input.fill(MAC_PATH)
  await dlg.getByRole('button', { name: '保存并导入' }).click()
  assert.equal(state.saveCalls, 2)
  await dlg.getByText('导入完成').waitFor({ state: 'visible', timeout: 10000 })
  const doneText = await dlg.innerText()
  assert.match(doneText, /导入 1 份成功（共分 2 批）/, doneText)
  assert.equal(state.pendingCount, 0)
  assert.equal(state.contracts, 501)
  assert.equal(state.syncCalls, 2, '合同超过 500 份时自动连续导入下一批')

  // 5. 进入系统：刷新后不再自动弹向导
  await dlg.getByRole('button', { name: '进入系统' }).click()
  await page.waitForLoadState('load')
  await page.waitForSelector('.app-sidebar')
  await page.waitForTimeout(500)
  assert.equal(await page.locator('.el-dialog:visible').count(), 0, '配置有效后刷新不再弹向导')
  assert.deepEqual(state.errors, [])
  await page.close()
}

async function scenarioOldUnavailableAndRetry(browser) {
  const state = makeState({
    sources: [OLD_PATH],
    unavailable: [OLD_PATH],
    failFirstSync: true,
  })
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
  await page.setDefaultTimeout(8000)
  await installMock(page, state)
  await page.goto('http://test.invalid/index.html#/')

  // 1. 全部目录不可用：自动弹出，旧路径预填并标不可用
  const dlg = dialog(page)
  await dlg.waitFor({ state: 'visible' })
  assert.match(await dlg.locator('.warn-box').innerText(), /旧路径在本机不可用/)
  assert.equal(await dlg.locator('.dir-row input').first().inputValue(), OLD_PATH)
  assert.match(await dlg.locator('.dir-tag').first().innerText(), /不可用/)

  // 2. 清空重填 + 浏览… 选目录
  await dlg.getByRole('button', { name: '清空重填' }).click()
  assert.equal(await dlg.locator('.dir-row input').first().inputValue(), '')
  await dlg.getByRole('button', { name: '浏览…' }).click()
  await page.waitForTimeout(200)
  assert.equal(await dlg.locator('.dir-row input').first().inputValue(), MAC_PATH)

  // 3. 保存后导入失败：显示原因，可重试
  await dlg.getByRole('button', { name: '保存并导入' }).click()
  await dlg.locator('.ob-error').waitFor({ state: 'visible' })
  assert.match(await dlg.locator('.ob-error').innerText(), /导入失败：模拟导入失败/)
  assert.equal(await dlg.getByRole('button', { name: '重试导入' }).count(), 1)

  await dlg.getByRole('button', { name: '重试导入' }).click()
  await dlg.getByText('导入完成').waitFor({ state: 'visible', timeout: 10000 })
  assert.match(await dlg.innerText(), /共分 2 批/)
  assert.equal(state.pendingCount, 0)
  await dlg.getByRole('button', { name: '进入系统' }).click()
  await page.waitForLoadState('load')
  await page.waitForSelector('.app-sidebar')
  await page.waitForTimeout(400)
  assert.equal(await page.locator('.el-dialog:visible').count(), 0)
  assert.deepEqual(state.errors, [])
  await page.close()
}

async function scenarioPartialUnavailable(browser) {
  const state = makeState({
    sources: ['/Users/tester/合同下载', OLD_PATH],
    unavailable: [OLD_PATH],
  })
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
  await page.setDefaultTimeout(8000)
  await installMock(page, state)
  await page.goto('http://test.invalid/index.html#/data')
  await page.waitForSelector('.data-page')
  await page.waitForTimeout(600)
  assert.equal(await page.locator('.el-dialog:visible').count(), 0, '部分目录不可用不自动弹向导')
  assert.equal(await page.getByRole('button', { name: '打开设置向导' }).count(), 0)
  assert.match(await page.locator('.data-page').innerText(), /不可连接/)
  assert.deepEqual(state.errors, [])
  await page.close()
}

;(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    await scenarioUnconfigured(browser)
    await scenarioOldUnavailableAndRetry(browser)
    await scenarioPartialUnavailable(browser)
    console.log('onboarding OK')
  } finally {
    await browser.close()
  }
})().catch(e => {
  console.error(e)
  process.exitCode = 1
})
