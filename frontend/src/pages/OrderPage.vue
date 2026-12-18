<template>
  <div class="order-page">
    <div class="page-head">
      <div>
        <div class="page-title">下单</div>
        <div class="page-sub">选择供应商后自动带入历史合同与可确认价格；核对产品明细、付款方式与甲方信息后，导出《产品订购清单》。</div>
      </div>
    </div>

    <div v-if="supplierName" class="context-bar order-context">
      <div class="ctx-main">
        <span class="ctx-avatar">{{ (supplier?.name || supplierName).slice(0, 1) }}</span>
        <b class="ctx-name">{{ supplier?.name || supplierName }}</b>
        <span class="ctx-sep">·</span>
        <span class="ctx-meta">已选 {{ items.length }} 个产品</span>
        <span class="ctx-sep">·</span>
        <span class="ctx-meta">总金额 <b class="ctx-total">¥{{ fmt(total) }}</b></span>
      </div>
      <button type="button" class="ctx-link" @click="scrollToSummary">查看汇总与导出</button>
    </div>

    <el-card v-if="bannerText" class="block expiry-card" :class="{ 'expiry-card-urgent': bannerUrgent }">
      <div class="expiry-head">
        <div class="expiry-head-text">
          <div class="expiry-title"><span class="expiry-ico"><el-icon><Warning /></el-icon></span>合同到期提醒</div>
          <div class="expiry-summary">{{ bannerText }}</div>
        </div>
        <el-button @click="goExpiry()">查看全部</el-button>
      </div>
      <div v-if="upcomingSuppliers.length" class="expiry-list">
        <div v-for="it in upcomingSuppliers" :key="it.供应商" class="expiry-item">
          <span class="expiry-dot" :style="{ background: bucketColor(it) }" />
          <span class="expiry-name">{{ it.供应商 }}</span>
          <span class="expiry-date">{{ cnDate(it.到期日) }}</span>
          <span class="expiry-days" :style="{ color: bucketColor(it) }">{{ dayText(it) }}</span>
        </div>
      </div>
    </el-card>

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

    <el-card v-if="supplier" id="orderContract" tabindex="-1" class="block contract-card" :class="contractTone">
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
        供应商整体合同有效期：{{ currentExpiry.起始日 ? cnDate(currentExpiry.起始日) + ' 至 ' : '至 ' }}
        <b>{{ cnDate(currentExpiry.到期日) }}</b>
        <span class="cb-tag">{{ dayText(currentExpiry) }}</span>
        <span v-if="currentExpiry.待确认" class="cb-tag warn">需核对</span>
      </div>
      <div v-else-if="supplier.contract_count" class="cb-line">
        合同期限：<span class="warn-text">未登记到期日</span>
        <el-button link type="primary" @click="goExpiry(supplier.name)">去登记</el-button>
      </div>
      <div class="hint">{{ partyHint }}</div>
      <div class="hint">
        日期取自合同正文“已于…签订《购销框架合同》”一句。
        <template v-if="mainDate">本单引用 {{ mainDate }}，请核对当前甲方与合同有效期。</template>
        <template v-else>本单主合同日期将留空。</template>
      </div>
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
          popper-class="order-products"
          @change="onProductPick"
        >
          <el-option-group v-for="group in productGroups" :key="group.label" :label="group.label">
            <el-option v-for="p in group.products" :key="p.id" :label="p.name" :value="p.id">
              <div class="opt">
                <b v-html="hl(p.name)"></b>
                <span class="hint">{{ p.spec || '—' }} · {{ priceHint(p) }}</span>
              </div>
            </el-option>
          </el-option-group>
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
            <div class="hint">{{ row.priceHint || '请核对草稿单价' }}</div>
            <details v-if="row.sources?.length || row.history.length" class="hint">
              <summary>查看价格来源与参考价</summary>
              <div v-for="(source, i) in row.sources" :key="i">
                {{ source.supplier }} · ¥{{ source.price }} · {{ source.signed || '无落款日期' }} · {{ source.contract }}
              </div>
              <div v-if="row.history.length">产品库参考价（归属待确认） ¥{{ row.history.join(' / ¥') }}</div>
            </details>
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
          <template #default="{ row, $index }"><el-input :id="'price-' + $index" v-model="row.price" type="number" step="0.01" min="0" placeholder="0.00" /></template>
        </el-table-column>
        <el-table-column label="数量" width="100">
          <template #default="{ row, $index }"><el-input :id="'qty-' + $index" v-model="row.qty" type="number" step="any" min="0" placeholder="0" /></template>
        </el-table-column>
        <el-table-column label="总金额" width="120" align="right">
          <template #default="{ row }"><span class="amt">{{ lineCents(row.price, row.qty) != null ? fmt(amount(row)) : '—' }}</span></template>
        </el-table-column>
        <el-table-column label="备注" min-width="200">
          <template #default="{ row, $index }"><el-input :id="'remark-' + $index" v-model="row.remark" :placeholder="DEFAULT_REMARK" /></template>
        </el-table-column>
        <el-table-column width="56">
          <template #default="{ $index }"><el-button link type="danger" title="删除这一行" @click="removeItem($index)"><el-icon><Close /></el-icon></el-button></template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card v-if="items.length" class="block">
      <template #header><span class="step">4</span>付款方式</template>
      <div class="pay-row">
        <el-radio-group id="orderPayment" tabindex="-1" v-model="pay" class="pay-modes">
          <el-radio-button value="full">全额付款</el-radio-button>
          <el-radio-button value="p30" :disabled="belowThreshold">30% 预付</el-radio-button>
          <el-radio-button value="p50" :disabled="belowThreshold">50% 预付</el-radio-button>
        </el-radio-group>
        <el-popover placement="bottom-end" :width="352" trigger="click" popper-class="pay-set-pop">
          <template #reference>
            <el-button class="pay-set-btn" text>
              <el-icon><Setting /></el-icon>付款设置
            </el-button>
          </template>
          <div class="pop-set">
            <div class="pop-set-title">预付款门槛</div>
            <div class="pop-set-row">
              <label class="pop-set-label">预付款起订金额</label>
              <el-input-number v-model="threshold" :min="0" :step="1000" controls-position="right" @change="onThreshold" />
            </div>
            <div class="set-note">存本机浏览器，不跟数据走。订单满 ¥{{ fmt(threshold) }} 时可选择 30% 或 50% 预付；未满门槛时仅支持全额付款，原因会直接展示在付款方式下方。</div>
            <div class="pop-set-title">金额精度（按分核算）</div>
            <table class="rounding-table">
              <tr><td>订单总金额</td><td>¥{{ fmt(sample50.total) }}</td></tr>
              <tr><td>预付款 50%</td><td>¥{{ fmt(sample50.advance) }}</td></tr>
              <tr><td>尾款（总金额 − 预付款）</td><td>¥{{ fmt(sample50.balance) }}</td></tr>
              <tr><td>合计</td><td>¥{{ fmt(sample50.total) }}</td></tr>
            </table>
            <div class="set-note">预付款按约定比例四舍五入到分，尾款由总金额减去预付款；页面、汇总与 Word 共用同一份结果，避免两笔款都显示为 ¥{{ fmt(sample50.total / 2) }}。</div>
          </div>
        </el-popover>
      </div>
      <div class="pay-dyn">
        <div v-if="effectivePay === 'full'" class="pay-full">
          <el-icon><CircleCheck /></el-icon>
          <span>全额付款</span>
          <span>导出后一次性结清 <b>¥{{ fmt(payBreakdown.total) }}</b></span>
        </div>
        <div v-else class="pay-breakdown">
          <div class="pb-grid">
            <div class="pb-cell prepay">
              <div class="pb-k"><i></i>预付款 {{ payRate }}%</div>
              <div class="pb-v">¥{{ fmt(payBreakdown.advance) }}</div>
            </div>
            <div class="pb-cell tail">
              <div class="pb-k"><i></i>尾款</div>
              <div class="pb-v">¥{{ fmt(payBreakdown.balance) }}</div>
            </div>
            <div class="pb-cell all">
              <div class="pb-k"><i></i>订单总额</div>
              <div class="pb-v">¥{{ fmt(payBreakdown.total) }}</div>
            </div>
          </div>
          <div class="pb-note">
            <el-icon><InfoFilled /></el-icon>
            <span>按分核算：预付款按约定比例四舍五入到分，尾款 = 订单总额 − 预付款；页面、汇总与 Word 共用同一结果。</span>
          </div>
        </div>
      </div>
      <el-alert v-if="payNote" :type="belowThreshold ? 'warning' : 'info'" :closable="false" :title="payNote" show-icon class="pay-note" />
    </el-card>

    <el-card v-if="items.length" id="orderSummaryCard" class="block">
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
      <details class="checks" :key="firstError?.text" :open="checks.length > 0" :class="{ invalid: firstError }">
        <summary aria-live="polite">{{ checkSummary }}</summary>
        <div v-if="!checks.length">供应商、产品明细、付款金额与主合同日期已检查。</div>
        <div v-for="item in checks" :key="item.text" :class="{ 'warn-text': item.level !== '信息' }">
          {{ item.level }} · {{ item.text }}
          <el-button v-if="item.target" link type="primary" @click="focusCheck(item.target)">
            {{ item.target === 'orderContract' ? '查看合同' : '去核对' }}
          </el-button>
        </div>
      </details>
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
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { CircleCheck, Close, InfoFilled, Phone, Setting, Switch, Warning } from '@element-plus/icons-vue'

import {
  fetchProductCount,
  fetchSuppliers,
  fetchSystemInfo,
  searchProducts,
  type ExpiryItem,
  type Product,
  type Supplier,
} from '../api/client'
import { useSystem } from '../composables/useSystem'
import { buildMainContractDoc, buildOrderDoc, DEFAULT_REMARK, DELIVERY_ADDR_DEFAULT, ORDER_DELIVERY_YEAR } from '../order/docx'
import { lineCents, payment, validPrice, validQuantity } from '../order/money'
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
  sources: Product['price_sources']
  suggested?: number | null
  priceHint: string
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
  if (restored && Array.isArray(d.items)) {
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
        sources: Array.isArray(it.sources) ? it.sources : [],
        suggested: it.suggested,
        priceHint: String(it.priceHint || ''),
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

let revision = 0
watch([items, pay, partyAName, partyAInfo, deliveryAddr, threshold], () => {
  if (!draftReady.value) return
  revision++
  exported.value = false
}, { deep: true, flush: 'sync' })

// 合同到期：数据来自全局状态（侧栏徽标、提醒卡片、到期页共用）
const router = useRouter()
const { expiryData } = useSystem()
const emptyData = ref(false)
const partyAAuto = ref('')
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

const upcomingSuppliers = computed<ExpiryItem[]>(() => {
  const items = expiryData.value?.items || []
  return items
    .filter((it) => {
      if (!it.到期日) return false
      const bucket = it.档位 || bucketOf(daysLeft(it.到期日)) || 'unknown'
      return ['expired', 'd3', 'd7', 'd30'].includes(bucket)
    })
    .sort((a, b) => (daysLeft(a.到期日) ?? 99999) - (daysLeft(b.到期日) ?? 99999))
    .slice(0, 5)
})

function bucketColor(it: ExpiryItem): string {
  const bucket = it.档位 || bucketOf(daysLeft(it.到期日)) || 'unknown'
  return (BUCKET_META[bucket] || BUCKET_META.unknown).color
}

function goExpiry(q?: string) {
  router.push(q ? { path: '/expiry', query: { q } } : { path: '/expiry' })
}

function scrollToSummary() {
  const el = document.getElementById('orderSummaryCard')
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const partyGroups = computed(() => supplier.value?.parties || [])
const currentExpiry = computed<ExpiryItem | null>(() => {
  const name = supplier.value?.name
  return (expiryData.value?.items || []).find((it) => it.供应商 === name) || null
})
const contractTitle = computed(() => {
  if (!supplier.value) return ''
  const count = supplier.value.contract_count || supplier.value.history_count || 0
  if (mainDate.value) return `已有主合同 · 共 ${count} 份历史合同`
  if (count) return `当前甲方缺少主合同日期 · 共 ${count} 份历史合同`
  return '未找到该供应商的主合同记录'
})
const contractTone = computed(() => {
  const count = supplier.value?.contract_count || supplier.value?.history_count || 0
  const end = currentParty.value?.end || currentExpiry.value?.到期日
  if (end) {
    const dl = daysLeft(end)
    if (dl !== null && dl <= 7) return 'tone-red'
  }
  if (mainDate.value) return 'tone-green'
  if (count) return 'tone-amber'
  return 'tone-blue'
})
const currentParty = computed(() => partyGroups.value.find(g => g.name === partyAName.value))
const mainDate = computed(() => (partyGroups.value.length
  ? currentParty.value?.main_date : supplier.value?.main_contract_date) || '')
const partyHint = computed(() => {
  if (!supplier.value) return ''
  const groups = partyGroups.value
  const g = currentParty.value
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
  searchId++
  prodLoading.value = false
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

const productGroups = computed(() => {
  const mine = (p: Product) => p.suppliers?.includes(supplierName.value)
  return [
    { label: '当前供应商采购过的产品', products: productOptions.value.filter(mine) },
    { label: '其他产品（仅供参考）', products: productOptions.value.filter(p => !mine(p)) },
  ].filter(g => g.products.length)
})

function priceHint(p: Product) {
  const source = p.price_sources?.find(s => s.supplier === supplierName.value)
  if (source && p.suggested_price != null) {
    return `本供应商上次 ¥${p.suggested_price} · ${source.signed} · ${source.contract}`
  }
  if (source) return '缺少日期或价格冲突，请手填'
  if (p.price_sources?.length) return '暂无本供应商价格，其他供应商价格仅供参考'
  return p.price_history?.length ? '价格来源待确认，请手填' : '暂无历史价格'
}

let searchId = 0
async function searchProductsRemote(q: string) {
  const id = ++searchId
  const name = supplierName.value
  productQuery.value = q.trim()
  productOptions.value = []
  prodLoading.value = !!productQuery.value
  if (!prodLoading.value) return
  try {
    const res = await searchProducts(productQuery.value, name)
    if (id === searchId && name === supplierName.value) productOptions.value = res.items || []
  } catch (e) {
    if (id === searchId) ElMessage.error((e as Error).message)
  } finally {
    if (id === searchId) prodLoading.value = false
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
  if (!pay.value && belowThreshold.value) pay.value = 'full'
  items.value.push({
    key: p.id,
    name: p.name,
    spec: p.spec || '',
    image: images[0] || '',
    images,
    price: p.suggested_price == null ? '' : String(p.suggested_price),
    suggested: p.suggested_price,
    sources: p.price_sources,
    priceHint: priceHint(p),
    qty: '',
    remark: DEFAULT_REMARK,
    history: (p.price_history || []).filter(price => !p.price_sources?.some(s => s.price === price)),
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
  return (lineCents(it.price, it.qty) ?? 0) / 100
}

const totalCents = computed(() => items.value.reduce((sum, it) => sum + (lineCents(it.price, it.qty) ?? 0), 0))
const total = computed(() => totalCents.value / 100)
const belowThreshold = computed(() => total.value < threshold.value)
const settlement = computed(() => {
  try {
    return payment(totalCents.value, belowThreshold.value ? 'full' : pay.value || 'full')
  } catch {
    return null
  }
})
const payNote = computed(() => {
  if (!total.value) return ''
  if (belowThreshold.value) {
    return `当前总金额 ${fmt(total.value)} 元 ＜ ${threshold.value.toLocaleString('zh-CN', { maximumFractionDigits: 0 })} 元，未达到预付款起订金额，只能全额付款。`
  }
  return `当前总金额 ${fmt(total.value)} 元 ≥ ${threshold.value.toLocaleString('zh-CN', { maximumFractionDigits: 0 })} 元，可选择 30% 或 50% 预付款方式。`
})
const payDetail = computed(() => {
  const split = settlement.value
  if (!split || !pay.value) return ''
  if (belowThreshold.value || pay.value === 'full') return `付款方案：全额付款 ¥${fmt(split.total)}`
  const rate = pay.value === 'p30' ? 30 : 50
  return `付款方案：预付款 ¥${fmt(split.advance)}（${rate}%），尾款 ¥${fmt(split.balance)}（${100 - rate}%）`
})
// 付款方式分区展示（与预览一致）：全额提示或 预付款/尾款/订单总额 拆分
const effectivePay = computed<'full' | 'p30' | 'p50'>(() =>
  belowThreshold.value || !pay.value || pay.value === 'full' ? 'full' : pay.value,
)
const payRate = computed(() => (effectivePay.value === 'p30' ? 30 : 50))
const payBreakdown = computed(() => settlement.value || { advance: 0, balance: 0, total: total.value })
const sample50 = computed(() => {
  try {
    return payment(totalCents.value, 'p50')
  } catch {
    return { advance: 0, balance: 0, total: 0 }
  }
})

type Check = { level: '错误' | '提醒' | '信息'; text: string; target?: string }
const checks = computed(() => {
  const results: Check[] = []
  items.value.forEach((it, i) => {
    const row = `第 ${i + 1} 行 ${it.name}`
    const price = Number(it.price)
    if (!validPrice(it.price)) {
      results.push({ level: '错误', text: row + ' 请填写非负单价，最多两位小数', target: 'price-' + i })
    } else if (!price) {
      const explained = it.remark.replace(DEFAULT_REMARK, '').trim()
      results.push({ level: explained ? '提醒' : '错误', text: row + (explained ? ' 零元，请核实用途' : ' 零元，请在备注写明赠品等用途'), target: 'remark-' + i })
    } else if (it.suggested != null && price !== it.suggested) {
      const gap = price - it.suggested
      results.push({ level: '提醒', text: row + ` 比上次 ¥${fmt(it.suggested)} ${gap > 0 ? '上涨' : '下降'} ¥${fmt(Math.abs(gap))}`, target: 'price-' + i })
    }
    if (!validQuantity(it.qty)) results.push({ level: '错误', text: row + ' 请填写大于零的数量', target: 'qty-' + i })
    if (!it.image) results.push({ level: '信息', text: row + ' 无图片' })
  })
  if (!pay.value) results.push({ level: '错误', text: '请选择付款方式', target: 'orderPayment' })
  const split = settlement.value
  if (!split || Math.round(split.advance * 100) + Math.round(split.balance * 100) !== totalCents.value) {
    results.push({ level: '错误', text: '金额超出范围或付款合计不符，请核对产品明细', target: 'price-0' })
  }
  if (!mainDate.value) results.push({ level: '提醒', text: '当前甲方缺少主合同日期，清单将留空', target: 'orderContract' })
  const end = currentParty.value?.end || currentExpiry.value?.到期日
  if ((daysLeft(end) ?? 0) < 0) results.push({ level: '提醒', text: '合同已过期，请核对期限', target: 'orderContract' })
  return results
})
const firstError = computed(() => checks.value.find(c => c.level === '错误'))
const checkSummary = computed(() => {
  const counts = ['错误', '提醒', '信息'].map(level => {
    const n = checks.value.filter(c => c.level === level).length
    return n ? `${n} 项${level}` : ''
  }).filter(Boolean)
  return counts.length ? '订单检查 · ' + counts.join(' · ') : '订单检查通过'
})

function focusCheck(id: string) {
  const el = document.getElementById(id)
  el?.focus({ preventScroll: true })
  el?.scrollIntoView({ block: 'center' })
}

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
    if (saved.result === 'cancelled') {
      ElMessage.info('已取消保存，主体合同没有导出')
      return
    }
    if (saved.reason) ElMessage.warning({ message: saveText('主体合同', saved), duration: 8000 })
    else ElMessage.success(saveText('主体合同', saved))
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
  const error = firstError.value
  if (error || !pay.value) {
    ElMessage.warning(error?.text || '请选择付款方式')
    focusCheck(error?.target || 'orderPayment')
    return
  }
  exporting.value = true
  const version = revision
  try {
    const { blob, filename } = await buildOrderDoc({
      supplierName: supplier.value.name,
      partyAName: partyAName.value,
      mainDate: mainDate.value,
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
      totalCents: totalCents.value,
    })
    const saved = await saveBlob(blob, filename)
    if (saved.result === 'cancelled') {
      ElMessage.info('已取消保存，订购清单没有导出')
      return
    }
    exported.value = version === revision
    if (saved.reason) ElMessage.warning({ message: saveText('订购清单', saved), duration: 8000 })
    else ElMessage.success(saveText('订购清单', saved))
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
      router.replace('/expiry')
    }
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
  if (!PARTY_A_LIST.some((p) => p.name === partyAName.value)) {
    partyAName.value = PARTY_A_DEFAULT
    partyAInfo.value = partyAInfoOf(PARTY_A_DEFAULT)
  }
})
</script>

<style scoped>
.order-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.order-page .block {
  scroll-margin-top: calc(var(--context-bar-h) + 12px);
}

.step {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  margin-right: 8px;
  border-radius: 50%;
  background: var(--brand-tint);
  color: var(--brand);
  font-size: 11.5px;
  font-weight: 700;
  box-shadow: inset 0 0 0 1px rgba(37, 99, 235, 0.18);
  vertical-align: middle;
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
  color: var(--text-muted);
  font-size: 12px;
}

.hint .el-icon {
  margin-right: 4px;
  vertical-align: -2px;
}

.picked {
  background: var(--brand-tint);
  border: 1px solid var(--info-border);
  padding: 9px 12px;
  border-radius: 11px;
  min-width: 220px;
}

.picked b {
  color: var(--text-strong);
}

.tag {
  margin-left: 8px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--info-border);
  color: var(--brand-600);
  font-size: 11.5px;
  font-weight: 600;
}

.checks {
  margin-top: 14px;
  padding: 10px 14px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface);
  font-size: 12.5px;
  color: #3b4b60;
  line-height: 1.8;
}
.checks.invalid {
  border-color: #f1c9c9;
  background: #fef7f7;
  color: var(--danger-strong);
}
.checks.invalid summary {
  color: var(--danger-strong);
}
summary { cursor: pointer; font-weight: 600; color: var(--text-strong); }
:global(.order-products .el-select-dropdown__item) {
  height: auto;
  padding-block: 6px;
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
  border-radius: 9px;
  cursor: zoom-in;
  background: var(--surface-sunken);
  box-shadow: 0 0 0 1px rgba(15, 23, 42, 0.05);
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
  font-weight: 650;
  color: var(--text-strong);
  font-variant-numeric: tabular-nums;
}

/* 付款方式：保留 el-radio-button 语义与 .pay-modes 类名，外观做成预览的分段控件 */
.pay-row {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.pay-modes {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin: 0;
  padding: 3px;
  background: #eff3f8;
  border: 1px solid #e4eaf2;
  border-radius: 10px;
}

.pay-set-btn {
  margin-left: auto;
  padding: 0 10px;
  height: 30px;
  border-radius: 8px;
  color: var(--text-muted);
  font-size: 12.5px;
  font-weight: 500;
}

.pay-set-btn:hover {
  background: #eef2f7;
  color: var(--text);
}

.pay-dyn {
  margin-top: 13px;
}

.pay-full {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  background: #f7fafd;
  border: 1px solid var(--border-soft);
  border-radius: 10px;
  font-size: 13px;
  color: #33455c;
}

.pay-full .el-icon {
  color: var(--success);
  font-size: 16px;
  flex: none;
}

.pay-full span {
  color: var(--text-muted);
  font-size: 12.5px;
}

.pay-full b {
  margin-left: 4px;
  color: var(--text-strong);
  font-size: 13.5px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.pay-breakdown {
  padding: 11px 14px;
  background: #f8fafd;
  border: 1px solid var(--border-soft);
  border-radius: 11px;
}

.pb-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.pb-cell {
  min-width: 0;
}

.pb-k {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--text-muted);
}

.pb-k i {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 2px;
  flex: none;
}

.pb-v {
  margin-top: 2px;
  font-size: 17px;
  font-weight: 700;
  color: var(--text-strong);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.pb-cell.prepay .pb-k i {
  background: #f59e0b;
}

.pb-cell.tail .pb-k i {
  background: #60a5fa;
}

.pb-cell.all .pb-k i {
  background: #1e3a5f;
}

.pb-cell.all .pb-v {
  color: var(--brand-strong);
}

.pb-note {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed #e1e8f1;
  font-size: 11.5px;
  color: #7f8fa4;
  line-height: 1.55;
}

.pb-note .el-icon {
  color: #93a1b3;
  flex: none;
}

.pay-note {
  margin-top: 10px;
}

.pop-set-title {
  margin: 2px 0 5px;
  font-size: 12px;
  font-weight: 650;
  color: #4b5b70;
  letter-spacing: 0.03em;
}

.pop-set-title:not(:first-child) {
  margin-top: 11px;
}

.pop-set-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.pop-set-label {
  font-size: 12px;
  color: #4b5b70;
}

.set-note {
  margin-top: 6px;
  font-size: 11.5px;
  color: #8a99ad;
  line-height: 1.55;
}

.rounding-table {
  width: 100%;
  margin-top: 4px;
  border-collapse: collapse;
  font-size: 12.5px;
}

.rounding-table td {
  padding: 4px 6px;
  border-bottom: 1px dashed #eef1f5;
  color: #4b5b70;
}

.rounding-table td:last-child {
  text-align: right;
  font-weight: 600;
  color: var(--text-strong);
  font-variant-numeric: tabular-nums;
}

.rounding-table tr:last-child td {
  border-bottom: none;
  border-top: 1px solid var(--border-soft);
  padding-top: 6px;
}

.pay-modes :deep(.el-radio-button) {
  display: inline-flex;
}

.pay-modes :deep(.el-radio-button__inner) {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 16px;
  border: none;
  border-radius: 8px;
  background: transparent;
  box-shadow: none;
  color: #4b5b70;
  font-size: 13px;
  font-weight: 500;
  transition: all 0.15s;
}

.pay-modes :deep(.el-radio-button__inner:hover) {
  color: var(--text);
}

.pay-modes :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background: var(--brand);
  color: #fff;
  font-weight: 550;
  box-shadow: 0 2px 6px -1px rgba(37, 99, 235, 0.42);
}

.pay-modes :deep(.el-radio-button.is-disabled .el-radio-button__inner) {
  opacity: 0.45;
  cursor: not-allowed;
}

.total-line {
  margin: 4px 0;
  color: var(--text-muted);
}

.total {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-strong);
  font-variant-numeric: tabular-nums;
}

.pay-detail {
  color: var(--text-muted);
  font-size: 13px;
  margin-bottom: 10px;
}

.party-select {
  width: 320px;
}

.code {
  width: 220px;
}

.actions {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* 合同到期提醒卡片：预览的提醒卡观感 */
.expiry-card {
  border-color: var(--border);
}

.expiry-card-urgent {
  border-color: #f3d3c8;
}

.expiry-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.expiry-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 650;
  color: var(--text-strong);
  margin-bottom: 5px;
}

.expiry-ico {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--warning-tint);
  color: var(--warning);
  font-size: 15px;
  flex: none;
}

.expiry-card-urgent .expiry-ico {
  background: var(--danger-tint);
  color: var(--danger);
}

.expiry-card-urgent .expiry-title {
  color: var(--text-strong);
}

.expiry-summary {
  font-size: 12.5px;
  color: var(--text-muted);
  line-height: 1.6;
}

.expiry-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 2px 24px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--border);
}

.expiry-item {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 7px 4px;
  border-radius: 8px;
  font-size: 13px;
  min-width: 0;
}

.expiry-item:hover {
  background: #f8fafd;
}

.expiry-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
}

.expiry-name {
  flex: 1;
  min-width: 0;
  font-weight: 550;
  color: var(--text-strong);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.expiry-date {
  color: var(--text-muted);
  font-size: 12.5px;
  white-space: nowrap;
}

.expiry-days {
  white-space: nowrap;
  font-size: 12.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.contract-card.tone-red {
  background: var(--danger-tint);
  border-color: var(--danger-border);
}

.contract-card.tone-green {
  background: var(--success-tint);
  border-color: var(--success-border);
}

.contract-card.tone-amber {
  background: var(--warning-tint);
  border-color: var(--warning-border);
}

.contract-card.tone-blue {
  background: var(--info-tint);
  border-color: var(--info-border);
}

mark {
  background: var(--mark-tint);
  padding: 0 1px;
}

.cb-title {
  font-weight: 600;
  color: var(--text-strong);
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
  border-radius: 999px;
  background: var(--surface);
  color: var(--brand-600);
  font-size: 11px;
  font-weight: 600;
}

.cb-tag.warn {
  background: var(--warning-tint);
  color: var(--warning-strong);
}

.warn-text {
  color: var(--warning-strong);
}
</style>
