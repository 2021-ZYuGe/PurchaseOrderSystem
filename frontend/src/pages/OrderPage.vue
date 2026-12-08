<template>
  <div class="order-page">
    <teleport to="#expiry-slot">
      <el-button class="expiry-btn" @click="expiryOpen = true">
        合同到期<span v-if="badgeCount" class="badge">{{ badgeCount > 99 ? '99+' : badgeCount }}</span>
      </el-button>
    </teleport>
    <el-alert v-if="bannerText" :type="bannerUrgent ? 'error' : 'warning'" :closable="false" show-icon class="expiry-banner">
      <div class="banner-row">
        <span>{{ bannerText }}</span>
        <el-button size="small" @click="expiryOpen = true">查看并处理</el-button>
      </div>
    </el-alert>
    <ExpiryPanel v-model="expiryOpen" @changed="loadExpiry" />

    <el-alert
      v-if="pendingUnconfigured"
      type="warning"
      :closable="false"
      title="未配置合同目录"
      :description="pendingMessage || '请在 config/本机.json 的 contract_sources 中填写至少一个合同目录，保存后刷新页面。'"
      show-icon
    />
    <el-alert
      v-if="emptyData"
      type="error"
      :closable="false"
      title="产品库或供应商为空"
      description="请先导入合同（合同来源目录 → 一键更新），或检查数据库是否完整；页面不会显示虚假的 0 条结果。"
      show-icon
    />

    <el-card class="block">
      <template #header><span class="step">1</span>选择供应商</template>
      <div class="row">
        <el-select
          v-model="supplierName"
          filterable
          :filter-method="filterSuppliers"
          placeholder="输入供应商名称（支持模糊搜索）"
          no-data-text="无匹配结果"
          class="grow"
          @change="onSupplierChange"
        >
          <el-option v-for="s in supplierOptions" :key="s.id" :label="s.name" :value="s.name">
            <div class="opt">
              <b>{{ s.name }}</b>
              <span class="hint">产品 {{ s.product_count }} 个<template v-if="s.phone"> · 电话 {{ s.phone }}</template><template v-if="s.latest_sign_date"> · 最近签约 {{ s.latest_sign_date }}</template></span>
            </div>
          </el-option>
        </el-select>
        <div v-if="supplier" class="picked">
          <b>{{ supplier.name }}</b>
          <span class="tag">产品 {{ supplier.product_count }} 个</span>
          <div v-if="supplier.phone" class="hint"><el-icon><Phone /></el-icon>{{ supplier.phone }}</div>
        </div>
      </div>
    </el-card>

    <el-card v-if="supplier" class="block contract-card" :class="contractTone">
      <template #header>主合同状态</template>
      <div class="cb-title">{{ contractTitle }}</div>
      <div v-if="supplier.latest_sign_date" class="cb-line">
        最近签约：<b>{{ cnDate(supplier.latest_sign_date) }}</b>
        <span v-if="supplier.latest_sign_contract"> · {{ supplier.latest_sign_contract }}</span>
      </div>
      <div v-for="g in partyGroups" :key="g.name" class="cb-line">
        甲方：<b>{{ g.name || '未识别' }}</b> · {{ g.contracts }} 份 · 最近
        {{ g.latest_sign ? cnDate(g.latest_sign) : '无签约日期' }}<template v-if="g.latest_contract">（{{ g.latest_contract }}）</template>
        <div v-if="g.end" class="cb-sub">
          期限 {{ g.start ? cnDate(g.start) + ' 至 ' : '至 ' }}{{ cnDate(g.end) }}
          <span class="cb-tag">{{ g.pending ? '待确认' : dayInfo(g.end) }}</span>
        </div>
        <div v-else class="cb-sub">期限：未登记到期日</div>
      </div>
      <div v-if="currentExpiry && currentExpiry.到期日" class="cb-line">
        合同有效期：{{ currentExpiry.起始日 ? cnDate(currentExpiry.起始日) + ' 至 ' : '至 ' }}
        <b>{{ cnDate(currentExpiry.到期日) }}</b>
        <span class="cb-tag">{{ dayText(currentExpiry) }}</span>
        <span v-if="currentExpiry.待确认" class="cb-tag warn">需核对</span>
      </div>
      <div v-else-if="supplier.contract_count" class="cb-line">
        合同期限：<span class="warn-text">未登记到期日</span>
        <el-button link type="primary" @click="expiryOpen = true">去登记</el-button>
      </div>
      <div class="hint">{{ partyHint }}</div>
      <div class="hint">日期取自合同正文“已于…签订《购销框架合同》”一句。本次下单只需出《产品订购清单》，清单内自动引用该日期，无需重复签约主体合同。</div>
      <div v-if="pendingUnconfigured" class="hint warn-text">{{ pendingMessage }}</div>
      <template v-else-if="freshness">
        <div class="hint">
          数据更新 {{ (freshness.data_updated_at || '').slice(0, 16) }} · 合同台账 {{ freshness.contract_records }} 份 · 已收录 {{ pendingImported }} 个文件
        </div>
        <div v-if="pendingCount" class="hint warn-text">
          发现 {{ pendingCount }} 份新合同还没导入<template v-if="pendingLatest">（最新 {{ String(pendingLatest).slice(0, 10) }}）</template>
          <el-button link type="primary" :loading="syncing" @click="startSync">立即更新</el-button>
          <span v-if="syncMessage"> · {{ syncMessage }}</span>
        </div>
        <div v-else-if="pendingUnavailable.length" class="hint">
          合同来源目录未连接：{{ pendingUnavailable[0] }}
        </div>
        <div v-else-if="pendingCheckedAt" class="hint">已核对合同来源目录，没有未导入的新合同。</div>
      </template>
    </el-card>

    <el-card v-if="supplier" class="block">
      <template #header><span class="step">2</span>选择产品</template>
      <div class="row">
        <el-select
          v-model="productPick"
          filterable
          remote
          :remote-method="searchProductsRemote"
          :loading="prodLoading"
          placeholder="输入产品名称搜索，可添加多个产品"
          no-data-text="输入关键词搜索产品"
          class="grow"
          @change="onProductPick"
        >
          <el-option v-for="p in productOptions" :key="p.id" :label="p.name" :value="p.id">
            <div class="opt">
              <b v-html="hl(p.name)"></b>
              <span class="hint">{{ p.spec || '—' }}<template v-if="p.price_history?.length"> · 历史价 ¥{{ p.price_history.join('/¥') }}</template> · 下单 {{ p.order_count }} 次</span>
            </div>
          </el-option>
        </el-select>
        <span class="hint">已选 {{ items.length }} 个产品</span>
      </div>
    </el-card>

    <el-card v-if="items.length" class="block">
      <template #header><span class="step">3</span>核对产品与金额</template>
      <el-table :data="items" size="small" class="items">
        <el-table-column label="商品名称" min-width="220">
          <template #default="{ row }">
            <b>{{ row.name }}</b>
            <div v-if="row.history.length" class="hint">历史价: {{ row.history.slice(0, 3).map((v: number) => '¥' + v).join(' / ') }}</div>
            <div v-if="row.images.length > 1" class="hint">共 {{ row.images.length }} 张图，点右上角按钮切换</div>
          </template>
        </el-table-column>
        <el-table-column label="商品图片" width="96">
          <template #default="{ row }">
            <div class="thumb-wrap">
              <img v-if="row.image" :src="imgSrc(row.image)" class="thumb" @click="preview(row.image)" />
              <div v-else class="thumb noimg">无图</div>
              <button v-if="row.images.length > 1" class="img-switch" title="切换图片" @click="cycleImg(row.key)"><el-icon><Switch /></el-icon></button>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="规格" width="170">
          <template #default="{ row }"><span class="hint spec" :title="row.spec || ''">{{ row.spec || '—' }}</span></template>
        </el-table-column>
        <el-table-column label="单价（元）" width="120">
          <template #default="{ row }"><el-input v-model="row.price" type="number" step="0.01" min="0" placeholder="0.00" /></template>
        </el-table-column>
        <el-table-column label="数量" width="100">
          <template #default="{ row }"><el-input v-model="row.qty" type="number" step="1" min="0" placeholder="0" /></template>
        </el-table-column>
        <el-table-column label="总金额" width="120" align="right">
          <template #default="{ row }"><span class="amt">{{ amount(row) ? fmt(amount(row)) : '—' }}</span></template>
        </el-table-column>
        <el-table-column label="备注" min-width="200">
          <template #default="{ row }"><el-input v-model="row.remark" :placeholder="DEFAULT_REMARK" /></template>
        </el-table-column>
        <el-table-column width="56">
          <template #default="{ $index }"><el-button link type="danger" title="删除这一行" @click="removeItem($index)"><el-icon><Close /></el-icon></el-button></template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card v-if="items.length" class="block">
      <template #header><span class="step">4</span>付款方式</template>
      <div class="row">
        <label>预付款起订金额</label>
        <el-input-number v-model="threshold" :min="0" :step="1000" controls-position="right" @change="onThreshold" />
        <span class="hint">存本机浏览器，不跟数据走</span>
      </div>
      <el-radio-group v-model="pay" class="pay-modes">
        <el-radio-button value="full">全额付款</el-radio-button>
        <el-radio-button value="p30" :disabled="belowThreshold">30% 预付 + 70% 尾款</el-radio-button>
        <el-radio-button value="p50" :disabled="belowThreshold">50% 预付 + 50% 尾款</el-radio-button>
      </el-radio-group>
      <el-alert v-if="payNote" :type="belowThreshold ? 'warning' : 'info'" :closable="false" :title="payNote" show-icon />
    </el-card>

    <el-card v-if="items.length" class="block">
      <template #header><span class="step">5</span>汇总与甲方</template>
      <div class="total-line">总金额：<b class="total">{{ fmt(total) }} 元</b></div>
      <div class="pay-detail">{{ payDetail }}</div>
      <div class="row">
        <label>甲方（我方）</label>
        <el-select v-model="partyAName" class="party-select" @change="onPartyAChange">
          <el-option v-for="p in PARTY_A_LIST" :key="p.name" :label="p.name" :value="p.name" />
        </el-select>
        <el-input v-model="partyACode" readonly class="code" />
      </div>
      <div class="row">
        <label>联系人</label>
        <el-input v-model="partyAInfo.contact" @input="savePartyA" />
        <label>电话</label>
        <el-input v-model="partyAInfo.tel" @input="savePartyA" />
      </div>
      <div class="row">
        <label>邮箱</label>
        <el-input v-model="partyAInfo.email" @input="savePartyA" />
        <label>地址</label>
        <el-input v-model="partyAInfo.addr" @input="savePartyA" />
      </div>
      <div class="row">
        <label>送货地址</label>
        <el-input v-model="deliveryAddr" :placeholder="'留空则用默认：' + DELIVERY_ADDR_DEFAULT" class="grow" />
      </div>
      <div class="hint">地址只在这一单临时改，留空用默认地址；交货时间固定印 {{ ORDER_DELIVERY_YEAR }} 年，月/日导出后手填</div>
      <div class="row actions">
        <el-button type="primary" :loading="exporting" @click="exportDoc">导出订购清单（日常下单）</el-button>
        <el-button :loading="exportingMain" @click="exportMain">导出主体合同（需签时用）</el-button>
        <el-button link type="danger" @click="clearAll">清空重来</el-button>
      </div>
    </el-card>

    <el-dialog v-model="imgPreview" title="图片预览" width="520px">
      <img v-if="previewSrc" :src="previewSrc" style="width: 100%" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Close, Phone, Switch } from '@element-plus/icons-vue'

import {
  fetchContractStatus,
  fetchExpiry,
  fetchProductCount,
  fetchSuppliers,
  fetchSyncStatus,
  fetchSystemInfo,
  postJson,
  searchProducts,
  type ExpiryData,
  type ExpiryItem,
  type Freshness,
  type LegacyPending,
  type Product,
  type Supplier,
} from '../api/client'
import ExpiryPanel from '../components/ExpiryPanel.vue'
import { buildMainContractDoc, buildOrderDoc, DEFAULT_REMARK, DELIVERY_ADDR_DEFAULT, ORDER_DELIVERY_YEAR } from '../order/docx'
import { BUCKET_META, bucketOf, cnDate, daysLeft } from '../order/date'
import { companySuppliers } from '../order/suppliers'
import { saveBlob, saveText } from '../saveFile'
import {
  ORDER_PARTY_KEY,
  PARTY_A_CODES,
  PARTY_A_DEFAULT,
  PARTY_A_LIST,
  partyAInfoOf,
  savePartyAInfo,
  type PartyAInfo,
} from '../order/party'

type OrderItem = {
  key: string
  name: string
  spec: string
  image: string
  images: string[]
  price: string
  qty: string
  remark: string
  history: number[]
}

const THRESHOLD_KEY = 'payThreshold'
const norm = (s: string | undefined | null) => (s || '').toLowerCase().replace(/\s+/g, '')
const fmt = (n: number) => n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

function hl(text: string): string {
  const escapeHtml = (s: string) => s
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
  const src = String(text || '')
  const q = productQuery.value.trim().toLowerCase()
  if (!q) return escapeHtml(src)
  const idx = src.toLowerCase().indexOf(q)
  if (idx < 0) return escapeHtml(src)
  return escapeHtml(src.slice(0, idx)) + '<mark>' + escapeHtml(src.slice(idx, idx + q.length)) + '</mark>' + escapeHtml(src.slice(idx + q.length))
}

const suppliers = ref<Supplier[]>([])
const supplierName = ref('')
const activeSupplierName = ref('')
const supplier = computed(() => suppliers.value.find((s) => s.name === supplierName.value) || null)
const supplierOptions = ref<Supplier[]>([])

const productPick = ref('')
const productQuery = ref('')
const productOptions = ref<Product[]>([])
const prodLoading = ref(false)

const items = ref<OrderItem[]>([])
const exported = ref(false)
const pay = ref<'full' | 'p30' | 'p50' | ''>('')
const threshold = ref(loadThreshold())

const partyAName = ref(localStorage.getItem(ORDER_PARTY_KEY) || PARTY_A_DEFAULT)
const partyAInfo = ref<PartyAInfo>(partyAInfoOf(partyAName.value))
const partyACode = computed(() => PARTY_A_CODES[partyAName.value] || '')
const deliveryAddr = ref('')

const imgPreview = ref(false)
const previewSrc = ref('')
const exporting = ref(false)
const exportingMain = ref(false)

// 草稿：刷新 / 一键更新后恢复已填内容；系统重新启动后从空白开始（清掉草稿）
const DRAFT_KEY = 'orderDraft_v1'
const BOOT_KEY = 'orderBootId'
const draftReady = ref(false)

function saveDraft() {
  if (!draftReady.value) return
  try {
    localStorage.setItem(DRAFT_KEY, JSON.stringify({
      supplierName: supplierName.value,
      items: items.value,
      pay: pay.value,
      partyAName: partyAName.value,
      partyAInfo: partyAInfo.value,
      deliveryAddr: deliveryAddr.value,
      exported: exported.value,
    }))
  } catch {
    /* 存储不可用就跳过，不阻塞下单 */
  }
}

function restoreDraft(list: Supplier[]): boolean {
  let d: any = null
  try {
    d = JSON.parse(localStorage.getItem(DRAFT_KEY) || 'null')
  } catch {
    d = null
  }
  if (!d || typeof d !== 'object') return false
  let restored = false
  if (typeof d.supplierName === 'string' && list.some((s) => s.name === d.supplierName)) {
    supplierName.value = d.supplierName
    activeSupplierName.value = d.supplierName
    restored = true
  }
  if (Array.isArray(d.items)) {
    items.value = d.items
      .filter((it: any) => it && typeof it.key === 'string' && typeof it.name === 'string')
      .map((it: any) => ({
        key: it.key,
        name: it.name,
        spec: String(it.spec || ''),
        image: String(it.image || ''),
        images: Array.isArray(it.images) ? it.images.map(String) : [],
        price: String(it.price ?? ''),
        qty: String(it.qty ?? ''),
        remark: String(it.remark ?? ''),
        history: Array.isArray(it.history) ? it.history.map(Number).filter((n: number) => Number.isFinite(n)) : [],
      }))
    restored = restored || items.value.length > 0
  }
  if (d.pay === 'full' || d.pay === 'p30' || d.pay === 'p50' || d.pay === '') pay.value = d.pay
  if (typeof d.partyAName === 'string' && PARTY_A_LIST.some((p) => p.name === d.partyAName)) {
    partyAName.value = d.partyAName
    if (!d.partyAInfo) partyAInfo.value = partyAInfoOf(d.partyAName)
  }
  if (d.partyAInfo && typeof d.partyAInfo === 'object') {
    partyAInfo.value = {
      contact: String(d.partyAInfo.contact || ''),
      tel: String(d.partyAInfo.tel || ''),
      email: String(d.partyAInfo.email || ''),
      addr: String(d.partyAInfo.addr || ''),
    }
  }
  if (typeof d.deliveryAddr === 'string') deliveryAddr.value = d.deliveryAddr
  if (typeof d.exported === 'boolean') exported.value = d.exported
  return restored
}

// 后端每个进程有自己的 boot_id：与本机记录不同 = 系统重新启动，而不是刷新 / 一键更新
async function sameRunAsBefore(): Promise<boolean> {
  try {
    const info = await fetchSystemInfo()
    const id = info.boot_id || ''
    if (!id) return true
    const same = localStorage.getItem(BOOT_KEY) === id
    localStorage.setItem(BOOT_KEY, id)
    return same
  } catch {
    return true // 判断不了就保留草稿，避免误清
  }
}

watch(
  [supplierName, items, pay, partyAName, partyAInfo, deliveryAddr, exported],
  saveDraft,
  { deep: true },
)

// 合同到期：入口徽标、横幅、面板
const expiryData = ref<ExpiryData | null>(null)
const expiryOpen = ref(false)
const freshness = ref<Freshness | null>(null)
const pendingCount = ref(0)
const pendingUnconfigured = ref(false)
const pendingMessage = ref('')
const pendingLatest = ref('')
const pendingSample = ref<string[]>([])
const pendingUnavailable = ref<string[]>([])
const pendingImported = ref(0)
const pendingCheckedAt = ref('')
const syncing = ref(false)
const syncMessage = ref('')
const emptyData = ref(false)
const partyAAuto = ref('')
const badgeCount = computed(() => {
  const c = expiryData.value?.counts || {}
  return (c.d3 || 0) + (c.d7 || 0) + (c.d30 || 0)
})
const bannerUrgent = computed(() => {
  const c = expiryData.value?.counts || {}
  return (c.expired || 0) + (c.d3 || 0) + (c.d7 || 0) > 0
})
const bannerText = computed(() => {
  const d = expiryData.value
  if (!d || !d.counts) return ''
  const c = d.counts
  const urgent = (c.expired || 0) + (c.d3 || 0) + (c.d7 || 0)
  const soon = (c.d30 || 0) + (c.d90 || 0)
  if (!urgent && !soon) return ''
  const parts: string[] = []
  if (c.expired) parts.push(`已过期 ${c.expired} 家`)
  if (c.d3) parts.push(`${c.d3} 家 3 天内到期`)
  if (c.d7) parts.push(`${c.d7} 家 1 周内到期`)
  if (c.d30) parts.push(`${c.d30} 家 1 个月内到期`)
  if (c.d90) parts.push(`${c.d90} 家 3 个月内到期`)
  return `合同到期：${parts.join(' · ')}（共 ${d.total} 家供应商，数据截至 ${d.today}）`
})

async function loadExpiry() {
  try {
    const j = await fetchExpiry()
    if (j.ok) expiryData.value = j.data
  } catch {
    /* 到期数据读不到就不显示 */
  }
  try {
    const st = await fetchContractStatus()
    if (st.ok && st.data) {
      freshness.value = st.data.freshness || null
      const p = (st.data.pending || {}) as LegacyPending
      pendingCount.value = p.待导入数量 ?? p.pending_count ?? 0
      pendingUnconfigured.value = !!p.未配置
      pendingMessage.value = p.配置说明 || ''
      pendingLatest.value = p.最新日期 || ''
      pendingSample.value = p.待导入样例 || []
      pendingUnavailable.value = p.不可用目录 || []
      pendingImported.value = st.data.freshness?.imported_files || 0
      pendingCheckedAt.value = p.检查时间 || ''
    }
  } catch {
    /* 新鲜度读不到就留空 */
  }
}

const partyGroups = computed(() => supplier.value?.parties || [])
const currentExpiry = computed<ExpiryItem | null>(() => {
  const name = supplier.value?.name
  return (expiryData.value?.items || []).find((it) => it.供应商 === name) || null
})
const contractTitle = computed(() => {
  if (!supplier.value) return ''
  const count = supplier.value.contract_count || supplier.value.history_count || 0
  const main = supplier.value.main_contract_date
  if (main) return `已有主合同 · 共 ${count} 份历史合同`
  if (count) return `有 ${count} 份历史合同，但未识别到主合同日期`
  return '该供应商走月结模式（无框架合同）'
})
const contractTone = computed(() => {
  const count = supplier.value?.contract_count || supplier.value?.history_count || 0
  const end = currentExpiry.value?.到期日
  if (end) {
    const dl = daysLeft(end)
    if (dl !== null && dl <= 7) return 'tone-red'
  }
  if (supplier.value?.main_contract_date) return 'tone-green'
  if (count) return 'tone-amber'
  return 'tone-blue'
})
const partyHint = computed(() => {
  if (!supplier.value) return ''
  const groups = partyGroups.value
  const g = groups.find((x) => x.name === partyAName.value)
  let text = ''
  if (groups.length && !g) {
    text = '该供应商没有这家甲方的合同，清单中的主合同日期将留空'
  } else if (g) {
    text = `该甲方 ${g.contracts} 份合同${g.main_date ? '，主合同日期取 ' + g.main_date : ''}`
  }
  if (partyAAuto.value && partyAAuto.value === partyAName.value) {
    text = (text ? text + ' · ' : '') + '已按历史合同自动选择'
  }
  return text
})

function dayInfo(end: string): string {
  const dl = daysLeft(end)
  if (dl === null) return '未登记'
  const meta = BUCKET_META[bucketOf(dl)] || BUCKET_META.unknown
  return dl < 0 ? `已过期 ${-dl} 天` : dl === 0 ? '今天到期' : `${meta.label} · 剩 ${dl} 天`
}

function dayText(it: ExpiryItem): string {
  if (!it.到期日) return ''
  const dl = it.剩余天数 != null ? it.剩余天数 : daysLeft(it.到期日)
  if (dl === null) return ''
  const meta = BUCKET_META[it.档位 || bucketOf(dl)] || BUCKET_META.unknown
  return dl < 0 ? `已过期 ${-dl} 天` : dl === 0 ? '今天到期' : `${meta.label} · 剩 ${dl} 天`
}

function autoPickPartyA() {
  partyAAuto.value = ''
  const groups = partyGroups.value.filter((g) => g.name && (g.contracts || 0) > 0)
  if (!groups.length) return
  if (groups.some((g) => g.name === partyAName.value)) return
  const target = groups[0]
  partyAName.value = target.name
  partyAAuto.value = target.name
  localStorage.setItem(ORDER_PARTY_KEY, target.name)
  partyAInfo.value = partyAInfoOf(target.name)
}

function onVisible() {
  if (!document.hidden) loadExpiry()
}

async function startSync() {
  if (syncing.value) return
  syncing.value = true
  syncMessage.value = '正在启动…'
  try {
    const r = await postJson<{ ok: boolean; error?: string; total?: number }>('/api/sync_contracts', {})
    if (!r.ok) {
      syncing.value = false
      syncMessage.value = ''
      ElMessage.warning(r.error || '没有检测到需要导入的新合同')
      return
    }
    syncMessage.value = `正在解析 ${r.total || 0} 份合同…`
    const timer = window.setInterval(async () => {
      try {
        const st = await fetchSyncStatus()
        const d = st.data || { state: '', message: '' }
        if (d.message) syncMessage.value = d.message
        if (d.state === 'done') {
          clearInterval(timer)
          syncing.value = false
          ElMessage.success(d.message || '更新完成')
          setTimeout(() => location.reload(), 700)
        } else if (d.state === 'error') {
          clearInterval(timer)
          syncing.value = false
          ElMessage.error(d.message || '更新失败')
        }
      } catch {
        /* 网络抖动下一轮再试 */
      }
    }, 1500)
  } catch (e) {
    syncing.value = false
    ElMessage.error((e as Error).message)
  }
}

function loadThreshold(): number {
  const v = parseFloat(localStorage.getItem(THRESHOLD_KEY) || '')
  return Number.isFinite(v) && v >= 0 ? v : 70000
}

function filterSuppliers(q: string) {
  const ql = norm(q)
  supplierOptions.value = companySuppliers(suppliers.value)
    .filter((s) => norm(s.name).includes(ql))
    .slice(0, 12)
}

function onSupplierChange(name: string) {
  if (items.value.length) {
    if (!exported.value) {
      if (!window.confirm('换供应商会清空已选产品、单价和付款方式，继续？')) {
        supplierName.value = activeSupplierName.value
        return
      }
    }
    resetOrder()
  }
  activeSupplierName.value = name
  const s = suppliers.value.find((x) => x.name === name)
  if (s) {
    try {
      sessionStorage.setItem('lastSupplier', s.name)
    } catch {
      /* 忽略存储失败 */
    }
    productOptions.value = []
    productPick.value = ''
  }
  autoPickPartyA()
}

async function searchProductsRemote(q: string) {
  const ql = q.trim()
  productQuery.value = ql
  if (!ql) {
    productOptions.value = []
    return
  }
  prodLoading.value = true
  try {
    const res = await searchProducts(ql, 20)
    const mine = supplier.value?.name
    productOptions.value = [...(res.items || [])].sort((a, b) => {
      const sa = a.suppliers?.includes(mine || '') ? 1 : 0
      const sb = b.suppliers?.includes(mine || '') ? 1 : 0
      return sb - sa || (b.image ? 1 : 0) - (a.image ? 1 : 0) || (b.order_count || 0) - (a.order_count || 0)
    })
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    prodLoading.value = false
  }
}

function onProductPick(id: string) {
  const p = productOptions.value.find((x) => x.id === id)
  if (p) addProduct(p)
  productPick.value = ''
}

function addProduct(p: Product) {
  if (items.value.some((i) => i.key === p.id)) return
  const images = [p.image, ...(p.alt_images || [])].filter(Boolean) as string[]
  items.value.push({
    key: p.id,
    name: p.name,
    spec: p.spec || '',
    image: images[0] || '',
    images,
    price: p.price_history?.length ? String(p.price_history[0]) : '',
    qty: '',
    remark: DEFAULT_REMARK,
    history: p.price_history || [],
  })
}

function cycleImg(key: string) {
  const it = items.value.find((i) => i.key === key)
  if (!it || it.images.length < 2) return
  const i = it.images.indexOf(it.image)
  it.image = it.images[(i + 1) % it.images.length]
}

function removeItem(index: number) {
  items.value.splice(index, 1)
}

function amount(it: OrderItem): number {
  return (parseFloat(it.price) || 0) * (parseFloat(it.qty) || 0)
}

const total = computed(() => items.value.reduce((s, it) => s + amount(it), 0))
const belowThreshold = computed(() => total.value < threshold.value)
const payNote = computed(() => {
  if (!total.value) return ''
  if (belowThreshold.value) {
    return `当前总金额 ${fmt(total.value)} 元 ＜ ${threshold.value.toLocaleString('zh-CN', { maximumFractionDigits: 0 })} 元，未达到预付款起订金额，只能全额付款。`
  }
  return `当前总金额 ${fmt(total.value)} 元 ≥ ${threshold.value.toLocaleString('zh-CN', { maximumFractionDigits: 0 })} 元，可选择 30% 或 50% 预付款方式。`
})
const payDetail = computed(() => {
  const t = total.value
  if (!t) return ''
  if (belowThreshold.value) return `付款方案：全额付款 ¥${fmt(t)}`
  if (pay.value === 'p30') return `付款方案：预付款 ¥${fmt(t * 0.3)}（30%），尾款 ¥${fmt(t * 0.7)}（70%）`
  if (pay.value === 'p50') return `付款方案：预付款 ¥${fmt(t * 0.5)}（50%），尾款 ¥${fmt(t * 0.5)}（50%）`
  return `付款方案：全额付款 ¥${fmt(t)}`
})

// 低于门槛强制全款；空单就置全款（与旧页面一致）；跨过门槛后不自动改，由用户点 30%/50%
watch(
  belowThreshold,
  (below) => {
    if (below) pay.value = 'full'
  },
  { immediate: true },
)

function onThreshold(v: number | undefined) {
  const n = Number.isFinite(v) ? Math.max(0, Number(v)) : 0
  threshold.value = n
  localStorage.setItem(THRESHOLD_KEY, String(n))
}

function onPartyAChange(name: string) {
  partyAAuto.value = ''
  localStorage.setItem(ORDER_PARTY_KEY, name)
  partyAInfo.value = partyAInfoOf(name)
}

function savePartyA() {
  savePartyAInfo(partyAName.value, partyAInfo.value)
}

function resetOrder() {
  items.value = []
  pay.value = ''
  exported.value = false
  deliveryAddr.value = ''
  productPick.value = ''
  productOptions.value = []
  partyAAuto.value = ''
}

function clearAll() {
  if (!window.confirm('确定清空当前订单？')) return
  resetOrder()
  supplierName.value = ''
  activeSupplierName.value = ''
  try {
    sessionStorage.removeItem('lastSupplier')
    localStorage.removeItem(DRAFT_KEY)
  } catch {
    /* 忽略 */
  }
}

function imgSrc(file: string) {
  return `/图片/${encodeURIComponent(file)}`
}

function preview(file: string) {
  previewSrc.value = imgSrc(file)
  imgPreview.value = true
}

async function exportMain() {
  exportingMain.value = true
  try {
    const { blob, filename } = buildMainContractDoc({
      partyAName: partyAName.value,
      partyAAddr: String(partyAInfo.value.addr || '').trim(),
      supplierName: supplier.value?.name || '＿＿＿＿＿＿＿＿＿＿',
      supplierTel: supplier.value?.phone || '＿＿＿＿＿＿＿＿',
      payThreshold: threshold.value,
    })
    const saved = await saveBlob(blob, filename)
    if (saved === 'cancelled') {
      ElMessage.info('已取消保存，主体合同没有导出')
      return
    }
    ElMessage.success(saveText('主体合同', saved))
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    exportingMain.value = false
  }
}

async function exportDoc() {
  if (!supplier.value) {
    ElMessage.warning('请先选择供应商')
    return
  }
  if (!items.value.length) {
    ElMessage.warning('请先添加产品')
    return
  }
  if (!pay.value) {
    ElMessage.warning('请选择付款方式')
    return
  }
  exporting.value = true
  try {
    const group = supplier.value.parties?.find((g) => g.name === partyAName.value)
    const groups = supplier.value.parties || []
    const mainDate = (groups.length
      ? (group?.main_date || '')
      : (supplier.value.main_contract_date || '')) as string
    const { blob, filename } = await buildOrderDoc({
      supplierName: supplier.value.name,
      partyAName: partyAName.value,
      mainDate,
      items: items.value.map((it) => ({
        name: it.name,
        spec: it.spec,
        qty: it.qty,
        price: it.price,
        remark: it.remark,
        image: it.image,
        amount: amount(it),
      })),
      deliveryAddr: (deliveryAddr.value || '').trim() || DELIVERY_ADDR_DEFAULT,
      payMode: belowThreshold.value ? 'full' : pay.value,
      total: total.value,
    })
    const saved = await saveBlob(blob, filename)
    if (saved === 'cancelled') {
      ElMessage.info('已取消保存，订购清单没有导出')
      return
    }
    exported.value = true
    ElMessage.success(saveText('订购清单', saved))
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    exporting.value = false
  }
}

function applyInfo(name: string) {
  partyAInfo.value = partyAInfoOf(name)
}

onMounted(async () => {
  loadExpiry()
  document.addEventListener('visibilitychange', onVisible)
  try {
    const res = await fetchSuppliers(200)
    suppliers.value = res.items || []
    supplierOptions.value = companySuppliers(suppliers.value).slice(0, 12)
    // 系统重新启动：供应商、产品行、草稿一律从空白开始；刷新 / 一键更新才恢复草稿
    const sameRun = await sameRunAsBefore()
    if (!sameRun) {
      try {
        localStorage.removeItem(DRAFT_KEY)
        sessionStorage.removeItem('lastSupplier')
      } catch {
        /* 存储不可用就跳过 */
      }
    }
    const restored = sameRun && restoreDraft(suppliers.value)
    if (sameRun && !restored) {
      const last = sessionStorage.getItem('lastSupplier') || ''
      if (last && suppliers.value.some((s) => s.name === last)) {
        supplierName.value = last
        activeSupplierName.value = last
        autoPickPartyA()
      }
    }
    draftReady.value = true
    try {
      const pc = await fetchProductCount()
      emptyData.value = suppliers.value.length === 0 || (pc.total || 0) === 0
    } catch {
      /* 计数失败不阻塞下单 */
    }
    const qs = new URLSearchParams(location.search)
    const hashQ = location.hash.includes('?') ? new URLSearchParams(location.hash.split('?')[1]) : null
    if (qs.get('expiry') === '1' || hashQ?.get('expiry') === '1') {
      expiryOpen.value = true
    }
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
  if (!PARTY_A_LIST.some((p) => p.name === partyAName.value)) {
    partyAName.value = PARTY_A_DEFAULT
    partyAInfo.value = partyAInfoOf(PARTY_A_DEFAULT)
  }
})

onUnmounted(() => {
  document.removeEventListener('visibilitychange', onVisible)
})
</script>

<style scoped>
.order-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 1180px;
  margin: 0 auto;
}

.step {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  margin-right: 8px;
  border-radius: 50%;
  background: var(--brand);
  color: #fff;
  font-size: 12px;
}

.row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin: 8px 0;
}

.grow {
  flex: 1;
  min-width: 280px;
}

.opt {
  display: flex;
  flex-direction: column;
  line-height: 1.4;
}

.hint {
  color: var(--text-subtle);
  font-size: 12px;
}

.hint .el-icon {
  margin-right: 4px;
  vertical-align: -2px;
}

.picked {
  background: var(--brand-tint);
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  min-width: 220px;
}

.tag {
  margin-left: 8px;
  padding: 1px 8px;
  border-radius: 10px;
  background: var(--surface);
  color: var(--brand);
  font-size: 12px;
}

.items {
  margin-top: 6px;
}

/* 规格列压到 2 行：原来折 4 行把行高撑爆；完整内容鼠标悬停可见 */
.spec {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  line-height: 1.5;
}

.thumb-wrap {
  position: relative;
  width: 64px;
  height: 64px;
}

.thumb {
  width: 64px;
  height: 64px;
  object-fit: cover;
  border-radius: var(--radius-sm);
  cursor: zoom-in;
  background: var(--surface-sunken);
}

.noimg {
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-subtle);
  font-size: 10px;
}

.img-switch {
  position: absolute;
  right: -6px;
  top: -6px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border: none;
  border-radius: 50%;
  background: var(--brand);
  color: #fff;
  font-size: 11px;
  cursor: pointer;
}

.amt {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.pay-modes {
  margin: 8px 0 10px;
}

.total-line {
  margin: 4px 0;
}

.total {
  font-size: 20px;
  color: var(--danger);
  font-variant-numeric: tabular-nums;
}

.pay-detail {
  color: var(--text-muted);
  margin-bottom: 8px;
}

.party-select {
  width: 320px;
}

.code {
  width: 220px;
}

.actions {
  margin-top: 16px;
}

/* 按钮本体 teleport 到顶栏（见 App.vue 的 #expiry-slot），深底上要用浅色 */
.expiry-btn {
  height: 32px;
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(255, 255, 255, 0.35);
  color: #fff;
}

.expiry-btn:hover,
.expiry-btn:focus {
  background: rgba(255, 255, 255, 0.2);
  border-color: #fff;
  color: #fff;
}

.badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  margin-left: 6px;
  border-radius: 9px;
  background: var(--danger);
  color: #fff;
  font-size: 11px;
}

.banner-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.contract-card.tone-red {
  background: #fdecea;
}

.contract-card.tone-green {
  background: #e8f5e9;
}

.contract-card.tone-amber {
  background: #fff8e1;
}

.contract-card.tone-blue {
  background: var(--brand-tint);
}

mark {
  background: #fff3a3;
  padding: 0 1px;
}

.cb-title {
  font-weight: 600;
  margin-bottom: 6px;
}

.cb-line {
  line-height: 1.9;
}

.cb-sub {
  color: var(--text-muted);
  font-size: 12px;
}

.cb-tag {
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 9px;
  background: var(--surface);
  color: var(--brand);
  font-size: 11px;
}

.cb-tag.warn {
  background: #f3e5f5;
  color: #6a1b9a;
}

.warn-text {
  color: var(--warning);
}
</style>
