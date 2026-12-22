// node frontend/e2e/overview.js — 数据总览（供应商/产品库/合同台账）隔离测试
// 使用构建产物 + 本地模拟接口，不连接真实后端、不碰真实数据
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const path = require('node:path')

const dist = path.resolve(__dirname, '..', process.argv[2] || 'dist')

function makeSupplier(overrides) {
  const base = {
    id: 'S0000', name: '', phone: '', product_count: 0, contract_count: 0, history_count: 0,
    main_contract_date: null, latest_sign_date: null, latest_sign_contract: null,
    latest_signed_date: null, start_date: null, expiry_date: null, term_source: '', term_note: '',
    pending: false, parties: [],
    profile: {
      credit_code: '', contact: '', tel: '', email: '', addr: '', wechat: '', legal: '',
      bank_name: '', bank_account: '', bank_open: '', last_sign: '', has_profile: false,
    },
  }
  return { ...base, ...overrides, profile: { ...base.profile, ...(overrides.profile || {}) } }
}

function makeState() {
  return {
    supplierPuts: [],
    productPuts: [],
    suppliers: [
      makeSupplier({
        id: 'S0001', name: '测试玩具制造有限公司', phone: '13800001111',
        product_count: 2, contract_count: 3, history_count: 3,
        latest_sign_date: '2025-05-01', expiry_date: '2026-05-01',
        profile: {
          credit_code: '91440101X', contact: '张三', tel: '13800001111', addr: '广州',
          legal: '李四', bank_name: '测试玩具制造有限公司', bank_account: '6222',
          bank_open: '工行', last_sign: '2025-05-01', has_profile: true,
        },
      }),
      makeSupplier({
        id: 'S0002', name: '业务合作协议', phone: '',
        profile: { has_profile: false },
      }),
      makeSupplier({
        id: 'S0003', name: '目标供应商有限公司', phone: '13900002222',
        product_count: 1, contract_count: 1, history_count: 1,
        profile: { contact: '赵六', tel: '13900002222', has_profile: true },
      }),
    ],
    products: [
      {
        id: 'P0001', name: '亚克力牌', spec: '10cm', price_history: [12, 13], order_count: 5,
        image: 'a_main.png', alt_images: ['a_alt1.png', 'a_alt2.png'],
        aliases: ['旧名牌'], categories: ['物料'], suppliers: ['测试玩具制造有限公司'],
      },
      {
        id: 'P0002', name: '定制帆布袋', spec: '35*40', price_history: [8.5], order_count: 9,
        image: 'b.png', alt_images: [], aliases: [], categories: ['物料'],
        suppliers: ['目标供应商有限公司'],
      },
      {
        id: 'P0003', name: '空图产品', spec: '', price_history: [], order_count: 0,
        image: '', alt_images: [], aliases: [], categories: [], suppliers: [],
      },
    ],
    contracts: [
      {
        contract_no: 'T0002', file: 'T0002_测试采购合同.docx', supplier: '测试玩具制造有限公司',
        main_date: '2025-05-01', sign_dates: ['2025-05-02'], has_order_sheet: true,
        order_sheet_start: '2', party_a: '广州兴趣岛', start_date: '2025-05-01', end_date: '2026-05-01',
      },
      {
        contract_no: 'T0001', file: 'T0001_框架合同.docx', supplier: '目标供应商有限公司',
        main_date: '2024-01-01', sign_dates: [], has_order_sheet: false,
        order_sheet_start: null, party_a: '', start_date: null, end_date: null,
      },
    ],
    errors: [],
    lastContractQuery: null,
  }
}

function installMock(page, state) {
  page.on('pageerror', (e) => state.errors.push('pageerror: ' + e.message))
  return page.route('**/*', (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const key = url.pathname
    if (key === '/index.html' || key.startsWith('/assets/')) {
      return route.fulfill({ path: path.join(dist, key) })
    }
    if (key === '/api/settings/contract-sources') {
      return route.fulfill({ json: { configured: true, sources: ['/tmp/contracts'] } })
    }
    if (key === '/api/contract_status') {
      return route.fulfill({
        json: {
          ok: true,
          data: {
            freshness: { 合同记录: state.contracts.length, 数据更新时间: '2026-12-22' },
            pending: {
              未配置: false, 已配置: true, 不可用目录: [], 已检查目录: ['/tmp/contracts'],
              待导入数量: 0, 待导入样例: [], 检查时间: '2026-12-22 10:00:00',
            },
          },
        },
      })
    }
    if (key === '/api/contract_expiry') {
      return route.fulfill({ json: { ok: true, data: { today: '2026-12-22', total: 0, counts: {}, items: [] } } })
    }
    if (key === '/api/system/info') {
      return route.fulfill({ json: { boot_id: 'test', data_dir: '/tmp/data' } })
    }
    if (key === '/api/suppliers') {
      if (request.method() === 'PUT') {
        const payload = JSON.parse(request.postData() || '{}')
        state.supplierPuts.push(payload)
        const srcIndex = state.suppliers.findIndex((s) => s.name === payload.name)
        const src = srcIndex >= 0 ? state.suppliers[srcIndex] : null
        let merged = false
        if (src) {
          const newName = payload.new_name || payload.name
          const targetIndex = state.suppliers.findIndex((s) => s.name === newName && s !== src)
          if (targetIndex >= 0) {
            const target = state.suppliers[targetIndex]
            target.contract_count += src.contract_count
            target.product_count += src.product_count
            target.history_count += src.history_count
            if (payload.profile) {
              Object.assign(target.profile, payload.profile, { has_profile: true })
            }
            state.suppliers.splice(srcIndex, 1)
            merged = true
          } else {
            src.name = newName
            if (payload.profile) {
              Object.assign(src.profile, payload.profile, { has_profile: true })
              if (payload.profile.tel !== undefined) src.phone = payload.profile.tel
            }
          }
        }
        const finalName = merged ? (payload.new_name || payload.name) : (payload.new_name || payload.name)
        const supplier = state.suppliers.find((s) => s.name === finalName)
        return route.fulfill({
          json: {
            ok: true, supplier, merged,
            message: merged ? `已合并到「${finalName}」` : '已保存',
          },
        })
      }
      const offset = Number(url.searchParams.get('offset') || 0)
      const limit = Number(url.searchParams.get('limit') || 200)
      const items = offset >= state.suppliers.length ? [] : state.suppliers.slice(offset, offset + limit)
      return route.fulfill({ json: { total: state.suppliers.length, items } })
    }
    if (key === '/api/products/facets') {
      const cats = Array.from(new Set(state.products.flatMap((p) => p.categories || [])))
      return route.fulfill({ json: { categories: cats } })
    }
    if (key === '/api/products/match') {
      const name = url.searchParams.get('name') || ''
      const spec = url.searchParams.get('spec') || ''
      const hit = state.products.find((p) => p.name === name && (p.spec || '') === spec) || null
      return route.fulfill({ json: hit })
    }
    if (key === '/api/products') {
      const q = (url.searchParams.get('q') || '').trim().toLowerCase()
      const supplier = url.searchParams.get('supplier') || ''
      const category = url.searchParams.get('category') || ''
      const offset = Number(url.searchParams.get('offset') || 0)
      const limit = Number(url.searchParams.get('limit') || 50)
      let items = state.products.filter((p) => {
        if (supplier && !(p.suppliers || []).includes(supplier)) return false
        if (category && !(p.categories || []).includes(category)) return false
        if (q) {
          const text = `${p.name}|${p.spec}|${(p.aliases || []).join('|')}`.toLowerCase()
          if (!text.includes(q)) return false
        }
        return true
      })
      return route.fulfill({ json: { total: items.length, items: items.slice(offset, offset + limit) } })
    }
    if (key.startsWith('/api/products/') && request.method() === 'PUT') {
      const code = decodeURIComponent(key.split('/').pop())
      const payload = JSON.parse(request.postData() || '{}')
      state.productPuts.push({ code, payload })
      const srcIndex = state.products.findIndex((p) => p.id === code)
      const src = state.products[srcIndex]
      let merged = false
      if (src) {
        const target = state.products.find(
          (p) => p.id !== code && p.name === payload.name && (p.spec || '') === payload.spec,
        )
        if (target) {
          target.order_count = (target.order_count || 0) + (src.order_count || 0)
          target.suppliers = Array.from(new Set([...(target.suppliers || []), ...(src.suppliers || []), ...payload.suppliers]))
          target.aliases = Array.from(new Set([...(target.aliases || []), ...(src.aliases || []), ...payload.aliases]))
          target.categories = Array.from(new Set([...(target.categories || []), ...(src.categories || []), ...payload.categories]))
          target.price_history = Array.from(new Set([...(target.price_history || []), ...(src.price_history || [])])).slice(0, 5)
          const alts = Array.from(new Set([...(target.alt_images || []), src.image, ...payload.alt_images].filter(Boolean)))
          target.alt_images = alts.filter((x) => x !== target.image)
          if (!target.image && payload.image) target.image = payload.image
          state.products.splice(srcIndex, 1)
          merged = true
        } else {
          Object.assign(src, {
            name: payload.name, spec: payload.spec, aliases: payload.aliases,
            categories: payload.categories, suppliers: payload.suppliers,
            image: payload.image, alt_images: payload.alt_images,
          })
        }
      }
      const product = state.products.find((p) => p.id === (merged ? state.products.find((x) => x.name === payload.name)?.id : code))
        || state.products.find((p) => p.name === payload.name)
      return route.fulfill({
        json: {
          ok: true, code: product ? product.id : code, product, merged,
          merged_from: merged ? code : null,
          message: merged ? `已合并到「${product ? product.name : payload.name}」` : '已保存',
        },
      })
    }
    if (key === '/api/contracts') {
      const query = Object.fromEntries(url.searchParams.entries())
      state.lastContractQuery = query
      const q = (url.searchParams.get('q') || '').trim().toLowerCase()
      const supplier = url.searchParams.get('supplier') || ''
      const exact = url.searchParams.get('supplier_exact') === 'true'
      const offset = Number(url.searchParams.get('offset') || 0)
      const limit = Number(url.searchParams.get('limit') || 50)
      const items = state.contracts.filter((c) => {
        if (supplier) {
          if (exact ? c.supplier !== supplier : !c.supplier.includes(supplier)) return false
        }
        if (q) {
          const text = `${c.contract_no}|${c.file}|${c.supplier}`.toLowerCase()
          if (!text.includes(q)) return false
        }
        return true
      })
      return route.fulfill({ json: { total: items.length, items: items.slice(offset, offset + limit) } })
    }
    if (key === '/__alive' || key === '/__bye') {
      return route.fulfill({ status: 204 })
    }
    if (key.startsWith('/api/')) {
      return route.fulfill({ status: 204 })
    }
    return route.fulfill({ status: 204 })
  })
}

async function run(browser) {
  const state = makeState()
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
  await page.setDefaultTimeout(8000)
  await installMock(page, state)
  await page.goto('http://test.invalid/index.html#/data')
  await page.waitForSelector('.data-page')

  // 1. 侧边栏出现「数据总览」，位置在合同下载与数据更新之间
  const navLabels = await page.locator('.sb-item .label').allInnerTexts()
  assert.ok(navLabels.includes('数据总览'), '侧边栏应有数据总览入口')
  assert.ok(navLabels.indexOf('数据总览') > navLabels.indexOf('合同下载'))
  assert.ok(navLabels.indexOf('数据总览') < navLabels.indexOf('数据更新'))

  // 2. 数据更新页卡片可点击跳转到对应标签
  await page.locator('.stat-card.clickable', { hasText: '产品库' }).click()
  await page.waitForURL(/#\/overview\?tab=products/)
  await page.waitForSelector('.ov-tabbar')
  assert.match(await page.locator('.ov-tab.active').innerText(), /产品库/)
  await page.locator('.ov-table .el-table__row', { hasText: '亚克力牌' }).waitFor({ state: 'visible' })

  // 3. 直接进入数据总览（默认供应商标签）：未点过的产品库/合同台账标签也应显示真实总数，不能是 0
  await page.goto('http://test.invalid/index.html#/overview')
  await page.waitForSelector('.ov-tabbar')
  await page.waitForTimeout(400)
  const initialTabTexts = await page.locator('.ov-tab').allInnerTexts()
  assert.ok(initialTabTexts.some((t) => /产品库（3）/.test(t)), `未点击时产品库标签应显示总数 3：${initialTabTexts}`)
  assert.ok(initialTabTexts.some((t) => /合同台账（2）/.test(t)), `未点击时合同台账标签应显示总数 2：${initialTabTexts}`)
  assert.match(await page.locator('.ov-tab.active').innerText(), /供应商/)
  assert.equal(
    await page.locator('.ov-sticky-head').evaluate((el) => getComputedStyle(el).position),
    'sticky',
    '标题与标签栏应吸顶（position: sticky）',
  )
  const supplierPane = page.locator('#pane-suppliers')
  assert.match(await supplierPane.locator('.pager-total').innerText(), /共 3 家/)
  assert.doesNotMatch(await supplierPane.locator('.pager').innerText(), /Total/i)
  const supplierRow = (name) => supplierPane.locator('.el-table__row').filter({ hasText: name })
  await supplierRow('业务合作协议').waitFor({ state: 'visible' })
  assert.match(await supplierRow('业务合作协议').innerText(), /0 合同/)
  assert.match(await supplierRow('业务合作协议').innerText(), /下单页不显示/)
  const supplierSearch = page.locator('.ov-sticky-head').getByPlaceholder('搜索供应商名称…')
  await supplierSearch.fill('目标')
  await page.waitForTimeout(100)
  assert.equal(await supplierPane.locator('.el-table__row').count(), 1)
  await supplierSearch.fill('')
  await page.waitForTimeout(100)
  assert.equal(await supplierPane.locator('.el-table__row').count(), 3)

  // 编辑档案（不改名）：确认框不出现合并说明
  await supplierRow('测试玩具制造有限公司').getByRole('button', { name: '编辑' }).click()
  const supplierDrawer = page.locator('.el-drawer:visible')
  await supplierDrawer.waitFor({ state: 'visible' })
  const contactInput = supplierDrawer.locator('.el-form-item').filter({ hasText: '联系人' }).locator('input')
  await contactInput.fill('王五')
  await supplierDrawer.getByRole('button', { name: '保存' }).click()
  const supplierDialog = page.locator('.el-dialog:visible')
  await supplierDialog.waitFor({ state: 'visible' })
  const dlgText1 = await supplierDialog.innerText()
  assert.match(dlgText1, /联系人/)
  assert.match(dlgText1, /张三/)
  assert.match(dlgText1, /王五/)
  assert.doesNotMatch(dlgText1, /合并到/)
  await supplierDialog.getByRole('button', { name: '取消' }).click()
  await supplierDialog.waitFor({ state: 'hidden' })
  assert.equal(state.supplierPuts.length, 0, '取消不应提交')

  await supplierDrawer.getByRole('button', { name: '保存' }).click()
  await supplierDialog.waitFor({ state: 'visible' })
  await supplierDialog.getByRole('button', { name: '确认修改' }).click()
  await supplierDrawer.waitFor({ state: 'hidden' })
  assert.equal(state.supplierPuts.length, 1)
  assert.deepEqual(state.supplierPuts[0], {
    name: '测试玩具制造有限公司',
    profile: { contact: '王五' },
  })
  await page.waitForTimeout(200)

  // 改成已存在的供应商名：确认框说明合并，确认后合并
  await supplierRow('业务合作协议').getByRole('button', { name: '编辑' }).click()
  await supplierDrawer.waitFor({ state: 'visible' })
  const nameInput = supplierDrawer.locator('.el-form-item').filter({ hasText: '供应商名称' }).locator('input')
  await nameInput.fill('目标供应商有限公司')
  await supplierDrawer.getByRole('button', { name: '保存' }).click()
  await supplierDialog.waitFor({ state: 'visible' })
  const mergeText = await supplierDialog.innerText()
  assert.match(mergeText, /目标名称已存在/)
  assert.match(mergeText, /合并到「目标供应商有限公司」/)
  assert.match(mergeText, /不会自动归并/)
  await supplierDialog.getByRole('button', { name: '确认修改' }).click()
  await supplierDrawer.waitFor({ state: 'hidden' })
  assert.equal(state.supplierPuts.length, 2)
  assert.equal(state.supplierPuts[1].new_name, '目标供应商有限公司')
  await page.waitForTimeout(200)
  assert.equal(await supplierPane.locator('.el-table__row').count(), 2)
  assert.equal(await supplierRow('业务合作协议').count(), 0)

  // 4. 产品库：搜索 / 编辑图片切换 / 撞名合并
  await page.locator('.ov-tab', { hasText: '产品库' }).click()
  await page.waitForURL(/#\/overview\?tab=products/)
  await page.locator('.ov-table .el-table__row', { hasText: '亚克力牌' }).waitFor({ state: 'visible' })
  const productPane = page.locator('#pane-products')
  await productPane.locator('.pager-total').waitFor({ state: 'visible' })
  assert.match(await productPane.locator('.pager-total').innerText(), /共 3 项/)
  assert.doesNotMatch(await productPane.locator('.pager').innerText(), /Total/i)
  const productRow = (name) => productPane.locator('.el-table__row').filter({ hasText: name })
  assert.match(await productRow('亚克力牌').innerText(), /旧名牌/)
  assert.match(await productRow('亚克力牌').innerText(), /¥12 \/ ¥13/)

  const productSearch = page.locator('.ov-sticky-head').getByPlaceholder('搜索产品名称 / 规格 / 别名…')
  await productSearch.fill('帆布袋')
  await page.waitForTimeout(600)
  assert.equal(await productPane.locator('.el-table__row').count(), 1)
  await productSearch.fill('')
  await page.waitForTimeout(600)
  assert.equal(await productPane.locator('.el-table__row').count(), 3)

  await productRow('亚克力牌').getByRole('button', { name: '编辑' }).click()
  const productDrawer = page.locator('.el-drawer:visible')
  await productDrawer.waitFor({ state: 'visible' })
  assert.equal(await productDrawer.locator('.img-card').count(), 3)
  const imgCard = (file) => productDrawer.locator('.img-card').filter({
    has: page.locator(`img[src*="${encodeURIComponent(file)}"]`),
  })
  await imgCard('a_alt1.png').getByRole('button', { name: '设为主图' }).click()
  assert.match(await imgCard('a_alt1.png').innerText(), /主图/)
  assert.match(await imgCard('a_main.png').innerText(), /备选/)
  await imgCard('a_alt2.png').getByRole('button', { name: '移除备选' }).click()
  assert.match(await imgCard('a_alt2.png').innerText(), /已移除/)

  const pNameInput = productDrawer.locator('.el-form-item').filter({ hasText: '产品名称' }).locator('input')
  const pSpecInput = productDrawer.locator('.el-form-item').filter({ hasText: '规格' }).locator('input')
  await pNameInput.fill('定制帆布袋')
  await pSpecInput.fill('35*40')
  await productDrawer.getByRole('button', { name: '保存' }).click()
  const productDialog = page.locator('.el-dialog:visible')
  await productDialog.waitFor({ state: 'visible' })
  const productMergeText = await productDialog.innerText()
  assert.match(productMergeText, /目标「名称 \+ 规格」已存在/)
  assert.match(productMergeText, /合并到「定制帆布袋/)
  assert.match(productMergeText, /图片保留为备选/)
  await productDialog.getByRole('button', { name: '取消' }).click()
  await productDialog.waitFor({ state: 'hidden' })
  assert.equal(state.productPuts.length, 0, '取消不应提交')
  await productDrawer.getByRole('button', { name: '保存' }).click()
  await productDialog.waitFor({ state: 'visible' })
  await productDialog.getByRole('button', { name: '确认修改' }).click()
  await productDrawer.waitFor({ state: 'hidden' })
  assert.equal(state.productPuts.length, 1)
  const put = state.productPuts[0]
  assert.equal(put.code, 'P0001')
  assert.equal(put.payload.name, '定制帆布袋')
  assert.equal(put.payload.spec, '35*40')
  assert.equal(put.payload.image, 'a_alt1.png')
  assert.deepEqual(put.payload.alt_images, ['a_main.png'])
  assert.deepEqual(put.payload.suppliers, ['测试玩具制造有限公司'])
  await page.waitForTimeout(300)
  assert.equal(await productRow('亚克力牌').count(), 0)
  assert.equal(await productPane.locator('.el-table__row').count(), 2)
  assert.match(await productPane.locator('.pager-total').innerText(), /共 2 项/)

  // 5. 合同台账：只读、展开详情
  await page.locator('.ov-tab', { hasText: '合同台账' }).click()
  await page.waitForURL(/#\/overview\?tab=contracts/)
  const contractPane = page.locator('#pane-contracts')
  await contractPane.locator('.pager-total').waitFor({ state: 'visible' })
  assert.match(await contractPane.locator('.pager-total').innerText(), /共 2 份/)
  assert.doesNotMatch(await contractPane.locator('.pager').innerText(), /Total/i)
  const contractRow = contractPane.locator('.el-table__row').filter({ hasText: 'T0002' })
  await contractRow.waitFor({ state: 'visible' })
  assert.equal(await contractPane.getByRole('button', { name: '编辑' }).count(), 0)
  await contractRow.locator('.el-table__expand-icon').click()
  await page.locator('.contract-detail').waitFor({ state: 'visible' })
  const detailText = await page.locator('.contract-detail').innerText()
  assert.match(detailText, /广州兴趣岛/)
  assert.match(detailText, /2025-05-01 ~ 2026-05-01/)
  assert.match(detailText, /T0002_测试采购合同\.docx/)
  assert.equal(state.lastContractQuery.supplier_exact, undefined)
  assert.deepEqual(state.errors, [])

  await page.close()
}

function makeManyState() {
  const state = makeState()
  const baseProduct = state.products[0]
  for (let i = 0; i < 60; i += 1) {
    state.products.push({
      ...baseProduct, id: `PX${i}`, name: `滚动测试产品${i}`, aliases: [], order_count: 1,
    })
    state.contracts.push({
      contract_no: `TX${String(i).padStart(4, '0')}`, file: `TX${i}.docx`,
      supplier: '测试玩具制造有限公司', main_date: null, sign_dates: [],
      has_order_sheet: false, order_sheet_start: null, party_a: '', start_date: null, end_date: null,
    })
    state.suppliers.push(makeSupplier({ id: `SX${i}`, name: `滚动测试供应商${i}` }))
  }
  return state
}

async function runStickyScrollTest(browser) {
  const state = makeManyState()
  const page = await browser.newPage({ viewport: { width: 1400, height: 640 } })
  await page.setDefaultTimeout(8000)
  await installMock(page, state)
  for (const [tab, paneId] of [
    ['suppliers', '#pane-suppliers'],
    ['products', '#pane-products'],
    ['contracts', '#pane-contracts'],
  ]) {
    await page.goto(`http://test.invalid/index.html#/overview?tab=${tab}`)
    await page.waitForSelector('.ov-sticky-head')
    await page.locator(`${paneId} .el-table__row`).first().waitFor({ state: 'visible' })
    await page.waitForTimeout(300)
    await page.evaluate(() => window.scrollTo(0, 600))
    await page.waitForTimeout(200)
    const scrollY = await page.evaluate(() => window.scrollY)
    assert.ok(scrollY > 100, `${tab} 页面应能滚动：${scrollY}`)
    const head = await page.locator('.ov-sticky-head').boundingBox()
    assert.ok(head && Math.abs(head.y) <= 1, `${tab} 吸顶头部应停在视口顶部：${JSON.stringify(head)}`)
    const toolbarBox = await page.locator('.ov-sticky-head .toolbar:visible').boundingBox()
    assert.ok(toolbarBox && toolbarBox.y < head.y + head.height,
      `${tab} 工具栏应随吸顶头部保持可见：${JSON.stringify(toolbarBox)}`)
    const header = await page.locator(`${paneId} .el-table__header-wrapper`).boundingBox()
    assert.ok(header && Math.abs(header.y - (head.y + head.height)) <= 2,
      `${tab} 表头应贴在吸顶头部下方：header=${JSON.stringify(header)} headH=${head.height}`)
    const headerText = await page.locator(`${paneId} .el-table__header-wrapper`).innerText()
    assert.ok(headerText.length > 0, `${tab} 表头文字应可见`)
    // 多页时出现「前往 __ 页」跳页输入框（中文），输入 2 回车后切到第 2 页
    const jump = page.locator(`${paneId} .el-pagination__jump`)
    await jump.waitFor({ state: 'visible' })
    const jumpText = await jump.innerText()
    assert.match(jumpText, /前往/, `${tab} 跳页文案应为中文「前往」：${jumpText}`)
    assert.doesNotMatch(jumpText, /Go to/i)
    assert.match(jumpText, /页/)
    const secondPageText = {
      suppliers: '滚动测试供应商59', products: '滚动测试产品59', contracts: 'TX0059',
    }[tab]
    const jumpInput = jump.locator('input')
    await jumpInput.fill('2')
    await jumpInput.press('Enter')
    await page.waitForTimeout(400)
    assert.equal((await page.locator(`${paneId} .el-pager li.is-active`).innerText()).trim(), '2')
    await page.locator(`${paneId} .el-table__row`, { hasText: secondPageText }).waitFor({ state: 'visible' })
  }
  assert.deepEqual(state.errors, [])
  await page.close()
}

;(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    await run(browser)
    await runStickyScrollTest(browser)
    console.log('overview OK')
  } finally {
    await browser.close()
  }
})().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
