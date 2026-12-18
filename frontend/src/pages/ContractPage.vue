<template>
  <div class="contract-page">
    <div class="page-head">
      <div>
        <div class="page-title">主合同</div>
        <div class="page-sub">续签自动带入档案信息，首次签约填完自动存入档案；生成前请核对公司名、账号、开户行、税率、金额与日期。</div>
      </div>
    </div>

    <div class="context-bar contract-context">
      <div class="ctx-main">
        <span class="ctx-label">当前</span>
        <b :class="{ 'ctx-placeholder': !modeLabel }">{{ modeLabel || '未选情况' }}</b>
        <span class="ctx-sep">·</span>
        <span :class="{ 'ctx-placeholder': !supplierLabel }">{{ supplierLabel || supplierPlaceholder }}</span>
        <span class="ctx-sep">·</span>
        <span :class="{ 'ctx-placeholder': !typeLabel }">{{ typeLabel || '未选合同类型' }}</span>
      </div>
    </div>

    <section class="steps-card" aria-label="填写步骤与必填进度">
      <div class="steps-row">
        <template v-for="(s, i) in steps" :key="s.key">
          <button
            type="button"
            class="stp-item"
            :class="{ done: s.done, current: s.current }"
            @click="goStep(s.target)"
          >
            <span class="stp-dot">{{ s.done ? '✓' : i + 1 }}</span>
            <span class="stp-label">{{ s.label }}</span>
          </button>
          <span v-if="i < steps.length - 1" class="stp-line" :class="{ done: s.done }" />
        </template>
      </div>
      <div class="prog-row">
        <span class="prog-text">必填项已完成 <b>{{ reqDone }}/{{ reqTotal }}</b></span>
        <span class="prog-bar"><span class="prog-fill" :class="{ full: reqTotal > 0 && reqDone === reqTotal }" :style="{ width: reqPct + '%' }" /></span>
        <span v-if="reqMissing.length" class="prog-missing">
          还差：{{ reqMissing.slice(0, 4).join('、') }}{{ reqMissing.length > 4 ? ' 等 ' + reqMissing.length + ' 项' : '' }}
        </span>
        <button v-if="reqMissing.length" type="button" class="link-btn" @click="locateNextMissing">定位下一缺项</button>
      </div>
    </section>

    <el-card id="c-mode" class="block">
      <template #header><span class="step">{{ 1 }}</span>这次是哪种情况</template>
      <div class="mode-row">
        <div class="mode-opt" :class="{ active: mode === 'renew' }" @click="chooseMode('renew')">
          <div class="mt">续签 / 到期重签 <span class="tag-old">老供应商</span></div>
          <div class="md">以前签过（在档案里能搜到）→ 联系人、地址、电话、邮箱、公户信息全自动带回来，你只改日期</div>
        </div>
        <div class="mode-opt" :class="{ active: mode === 'new' }" @click="chooseMode('new')">
          <div class="mt">首次签约 <span class="tag-new">新供应商</span></div>
          <div class="md">第一次合作 → 把对方给的信息填一遍；生成后自动存进档案，下次续签就不用再问了</div>
        </div>
      </div>
    </el-card>

    <el-card v-if="mode === 'renew'" id="c-sup" class="block">
      <template #header><span class="step">{{ 2 }}</span>选供应商</template>
      <div class="field">
        <label>输入公司名搜索（支持模糊匹配）</label>
        <el-select v-model="supName" filterable placeholder="如：深圳骐思创新电子科技有限公司" class="grow" @change="pickSup">
          <el-option v-for="s in arch" :key="s.name" :label="s.name" :value="s.name" />
        </el-select>
        <div class="hint">档案里共 <b>{{ arch.length }}</b> 家历史供应商。搜不到说明以前没签过这类合同，切到「首次签约」手填即可。</div>
      </div>
      <el-alert
        v-if="picked"
        type="success"
        :closable="false"
        :title="'已带入 ' + picked.name + ' 的历史信息' + (picked.last_sign ? '（上次签约：' + picked.last_sign + '）' : '')"
      >
        <template #default>
          <div v-if="picked.last_order_amount">最近合同金额 ¥{{ fmt(picked.last_order_amount) }}<span v-if="picked.last_order_date">（{{ picked.last_order_date }}）</span></div>
          <div>请重点核对：账号、开户行、税率、金额、这次的签约日期。</div>
          <div v-if="pickedTip.length" class="tip">{{ pickedTip }}</div>
        </template>
      </el-alert>
    </el-card>

    <el-card id="c-type" class="block">
      <template #header><span class="step">{{ stepType }}</span>合同类型</template>
      <div class="mode-row">
        <div class="mode-opt" :class="{ active: type === 'batch' }" @click="chooseType('batch')">
          <div class="mt">一次性发货（批采）</div>
          <div class="md">货一次性发到我方仓库，适用于大批量采购；使用集采模式合同模板</div>
        </div>
        <div class="mode-opt" :class="{ active: type === 'dropship' }" @click="chooseType('dropship')">
          <div class="mt">一件代发</div>
          <div class="md">供应商按单直发给客户，按月结算</div>
        </div>
        <div class="mode-opt" :class="{ active: type === 'simple' }" @click="chooseType('simple')">
          <div class="mt">单次简易版</div>
          <div class="md">单次采购、一次结清，使用《产品订购协议》简易模板</div>
        </div>
      </div>
      <div class="hint req-hint">{{ REQ_HINT[type] }}</div>
    </el-card>

    <el-card id="c-b" class="block">
      <template #header><span class="step">{{ stepB }}</span>乙方（供应商）信息</template>
      <div class="grid">
        <div class="field full">
          <label>公司全称 <span class="req">*</span></label>
          <el-input v-model="b.name" placeholder="须与营业执照一致" />
        </div>
        <div class="field">
          <label>统一社会信用代码 <span v-if="isReq('b_credit_code')" class="req">*</span></label>
          <el-input v-model="b.credit_code" />
        </div>
        <div class="field">
          <label>联系人 <span v-if="isReq('b_contact')" class="req">*</span></label>
          <el-input v-model="b.contact" />
        </div>
        <div class="field">
          <label>联系电话 <span v-if="isReq('b_tel')" class="req">*</span></label>
          <el-input v-model="b.tel" />
        </div>
        <div class="field">
          <label>联系邮箱 <span v-if="isReq('b_email')" class="req">*</span></label>
          <el-input v-model="b.email" />
        </div>
        <div class="field">
          <label>微信号</label>
          <el-input v-model="b.wechat" />
        </div>
        <div class="field full">
          <label>联系地址 <span class="req">*</span></label>
          <el-input v-model="b.addr" placeholder="须能收寄快递" />
        </div>
        <div class="sec-title">收款账户（必须对公）</div>
        <div class="field full">
          <label>开户名称</label>
          <el-input v-model="b.bank_name" :readonly="followCompany" placeholder="一般就是公司全称" />
          <el-checkbox v-model="followCompany">与公司全称一致</el-checkbox>
          <div v-if="b.bank_name && b.bank_name.trim() !== b.name.trim()" class="hint">开户名称与公司全称不同，请核对收款账户。</div>
        </div>
        <div class="field">
          <label>对公账号 <span v-if="isReq('b_bank_account')" class="req">*</span></label>
          <el-input v-model="b.bank_account" />
        </div>
        <div class="field">
          <label>开户行 <span v-if="isReq('b_bank_open')" class="req">*</span></label>
          <el-input v-model="b.bank_open" placeholder="精确到支行" />
        </div>
      </div>
    </el-card>

    <el-card id="c-a" class="block">
      <template #header><span class="step">{{ stepA }}</span>甲方（我方）信息<span class="sub">　已预填默认信息，改动会自动记住</span></template>
      <div class="grid">
        <div class="field full">
          <label>公司名称</label>
          <el-select v-model="a.name" class="grow">
            <el-option v-for="p in PARTY_A_LIST" :key="p.name" :label="p.name" :value="p.name" />
          </el-select>
        </div>
        <div class="field">
          <label>统一社会信用代码</label>
          <el-input v-model="a.credit_code" readonly />
        </div>
        <div class="field">
          <label>联系人</label>
          <el-input v-model="a.contact" />
        </div>
        <div class="field">
          <label>联系电话</label>
          <el-input v-model="a.tel" />
        </div>
        <div class="field">
          <label>联系邮箱</label>
          <el-input v-model="a.email" />
        </div>
        <div class="field full">
          <label>联系地址</label>
          <el-input v-model="a.addr" />
        </div>
      </div>
    </el-card>

    <el-card id="c-terms" class="block">
      <template #header><span class="step">{{ stepTerms }}</span>签约与商务条款</template>
      <div class="grid">
        <div class="field">
          <label>签约日期 <span class="req">*</span></label>
          <el-date-picker v-model="form.s_date" type="date" value-format="YYYY-MM-DD" class="grow" />
        </div>
        <div v-if="type !== 'simple'" class="field">
          <label>合同期限（年） <span class="req">*</span></label>
          <el-input v-model="form.s_years" />
        </div>
        <div class="field">
          <label>签署地</label>
          <el-input v-model="form.s_place" />
        </div>
        <div v-if="type !== 'dropship'" class="field">
          <label>本次订单总金额（元） <span class="req">*</span></label>
          <el-input v-model="form.t_order_amount" placeholder="如：12500 或 12500.50" />
          <div class="hint">续签选供应商后自动带入最近一份合同的金额，可修改。</div>
        </div>

        <div v-if="type !== 'dropship'" class="full">
          <div class="sec-title">付款方式</div>
          <div class="field narrow">
            <label>预付款起订金额（元）</label>
            <el-input v-model="form.t_pay_threshold" type="number" />
            <div class="hint">订单总金额达到此金额，才可选择预付款方式。</div>
          </div>
          <div class="pay-modes">
            <div class="pay-mode" :class="{ active: effectivePayMode === 'full' }" @click="choosePay('full')">全款</div>
            <div class="pay-mode" :class="{ active: effectivePayMode === 'p30', disabled: belowThreshold }" @click="choosePay('p30')">预付款 30% · 尾款 70%</div>
            <div class="pay-mode" :class="{ active: effectivePayMode === 'p50', disabled: belowThreshold }" @click="choosePay('p50')">预付款 50% · 尾款 50%</div>
          </div>
          <div class="hint">{{ payNote }}</div>
        </div>

        <div class="sec-title full">以下已按你的习惯预填，可临时改</div>
        <div class="field">
          <label>开票税率</label>
          <el-input v-model="form.tax_rate" />
        </div>
        <div class="field">
          <label>发票类型</label>
          <el-select v-model="form.invoice_type" class="grow">
            <el-option label="增值税专用发票" value="专票" />
            <el-option label="增值税普通发票" value="普票" />
          </el-select>
        </div>
        <div v-if="type === 'dropship'" class="field">
          <label>开票期限（工作日）</label>
          <el-input v-model="form.invoice_days" />
        </div>
        <div v-if="type === 'dropship'" class="field">
          <label>付款期限（工作日）</label>
          <el-input v-model="form.pay_days" />
        </div>
        <div v-if="type === 'dropship'" class="field">
          <label>交货周期（自然日）</label>
          <el-input v-model="form.delivery_days" />
        </div>
        <div v-if="type === 'dropship'" class="field">
          <label>对账确认（工作日）</label>
          <el-input v-model="form.reconcile_days" />
        </div>
        <div v-if="type === 'dropship'" class="field">
          <label>无效发货占比上限（%）</label>
          <el-input v-model="form.invalid_order_pct" />
        </div>
        <div class="field full">
          <label>交货地址（附件2用）</label>
          <el-input v-model="form.delivery_addr" placeholder="留空则保持模板原样" />
        </div>
      </div>
    </el-card>

    <el-card id="c-result" class="block">
      <el-alert v-if="msg.text" :type="msg.cls === 'ok' ? 'success' : 'error'" :closable="false" :title="msg.text" show-icon />
      <ul v-if="msg.todo.length" class="todo">
        <li v-for="(t, i) in msg.todo" :key="i">{{ t.slice(0, 80) }}</li>
      </ul>
      <div class="actions">
        <el-button :disabled="generating" @click="exportInfo">导出信息收集表（发给对方填）</el-button>
        <el-button :disabled="generating" @click="saveOnly">仅存入档案</el-button>
        <el-button type="primary" :loading="generating" @click="generate">生成合同 Word</el-button>
      </div>
      <div class="hint right">生成后请务必打开核对：公司名、账号、税额、金额、日期这几项。</div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'

import {
  fetchArchive,
  fetchExpiry,
  makeContract,
  makeInfoSheet,
  saveSupplier,
  type ArchiveSupplier,
  type ExpiryData,
  type ExpiryItem,
} from '../api/client'
import { todayCN } from '../order/date'
import { PARTY_A_CODES, PARTY_A_DEFAULT, PARTY_A_LIST, PARTY_A_INFO_DEFAULT } from '../order/party'
import { saveText, saveUrl } from '../saveFile'

type Mode = '' | 'renew' | 'new'
type Type = 'batch' | 'dropship' | 'simple'

const mode = ref<Mode>('')
const type = ref<Type>('batch')
const arch = ref<ArchiveSupplier[]>([])
const supName = ref('')
const picked = ref<ArchiveSupplier | null>(null)
const pickedTip = ref('')
const expiryMap = ref<Record<string, ExpiryItem>>({})
const generating = ref(false)
const msg = reactive<{ cls: 'ok' | 'err' | ''; text: string; todo: string[] }>({ cls: '', text: '', todo: [] })

const b = reactive({
  name: '', credit_code: '', contact: '', tel: '', email: '', wechat: '', addr: '',
  bank_name: '', bank_account: '', bank_open: '',
})
const a = reactive({
  name: PARTY_A_DEFAULT,
  credit_code: PARTY_A_CODES[PARTY_A_DEFAULT],
  contact: PARTY_A_INFO_DEFAULT.contact,
  tel: PARTY_A_INFO_DEFAULT.tel,
  email: PARTY_A_INFO_DEFAULT.email,
  addr: PARTY_A_LIST[0].addr,
})
const loadThreshold = (): number => {
  const v = parseFloat(localStorage.getItem('payThreshold') || '')
  return Number.isFinite(v) && v >= 0 ? v : 70000
}
const form = reactive({
  s_date: todayCN(),
  s_years: '1',
  s_place: '广州市天河区',
  t_order_amount: '',
  t_pay_threshold: String(loadThreshold()),
  tax_rate: '13%',
  invoice_type: '专票',
  invoice_days: '15',
  pay_days: '15',
  delivery_days: '10',
  reconcile_days: '2',
  invalid_order_pct: '10',
  delivery_addr: '',
})
const payMode = ref<'full' | 'p30' | 'p50'>('full')

const REQUIRED: Record<Type, [string, string][]> = {
  batch: [
    ['b_name', '公司全称'], ['b_credit_code', '统一社会信用代码'], ['b_contact', '联系人'],
    ['b_tel', '联系电话'], ['b_email', '联系邮箱'], ['b_addr', '联系地址'],
    ['b_bank_name', '开户名称'], ['b_bank_account', '对公账号'], ['b_bank_open', '开户行'],
    ['s_date', '签约日期'], ['s_years', '合同期限（年）'], ['t_order_amount', '本次订单总金额'],
  ],
  simple: [
    ['b_name', '公司全称'], ['b_contact', '联系人'], ['b_tel', '联系电话'], ['b_email', '联系邮箱'],
    ['b_addr', '联系地址'], ['b_bank_name', '开户名称'], ['b_bank_account', '开户账号'], ['b_bank_open', '开户行'],
    ['s_date', '签约日期'], ['t_order_amount', '本次订单总金额'],
  ],
  dropship: [
    ['b_name', '公司全称'], ['b_addr', '联系地址'], ['b_bank_account', '对公账号'],
    ['b_bank_open', '开户行'], ['s_date', '签约日期'],
  ],
}
const REQ_HINT: Record<Type, string> = {
  batch: '批采必填（对应模板黄色高亮）：公司全称、信用代码、联系人、电话、邮箱、地址、开户名称、对公账号、开户行、订单总金额、合同期限。',
  simple: '简易版必填（对应模板黄色高亮）：公司全称、联系人、电话、邮箱、地址、开户名称、开户账号、开户行、订单总金额。',
  dropship: '一件代发必填：公司全称、联系地址、对公账号、开户行、签约日期。',
}

const stepType = computed(() => (mode.value === 'renew' ? 3 : 2))
const stepB = computed(() => (mode.value === 'renew' ? 4 : 3))
const stepA = computed(() => stepB.value + 1)
const stepTerms = computed(() => stepB.value + 2)

// 步骤条与必填进度：纯展示层，复用现有 REQUIRED 规则与 focusFirstMissing
const steps = computed(() => {
  const req = REQUIRED[type.value] || []
  const bReq = req.filter(([k]) => k.startsWith('b_'))
  const formReq = req.filter(([k]) => !k.startsWith('b_'))
  const bDone = bReq.length > 0 && bReq.every(([k]) => fieldValue(k).trim() !== '')
  const formDone = formReq.length > 0 && formReq.every(([k]) => fieldValue(k).trim() !== '')
  const list: { key: string; label: string; target: string; done: boolean }[] = [
    { key: 'mode', label: '签约情况', target: 'c-mode', done: !!mode.value },
  ]
  if (mode.value === 'renew') list.push({ key: 'sup', label: '选供应商', target: 'c-sup', done: !!picked.value })
  list.push(
    { key: 'type', label: '合同类型', target: 'c-type', done: !!type.value },
    { key: 'b', label: '乙方信息', target: 'c-b', done: bDone },
    { key: 'a', label: '甲方信息', target: 'c-a', done: !!a.name.trim() },
    { key: 'terms', label: '签约与商务条款', target: 'c-terms', done: formDone },
    { key: 'result', label: '生成合同', target: 'c-result', done: msg.cls === 'ok' },
  )
  const currentIdx = list.findIndex((s) => !s.done)
  return list.map((s, i) => ({ ...s, current: i === currentIdx }))
})

const reqStats = computed(() => {
  const req = REQUIRED[type.value] || []
  const missing = req.filter(([k]) => fieldValue(k).trim() === '')
  return {
    total: req.length,
    done: req.length - missing.length,
    missing: missing.map(([, label]) => label),
    missingItems: missing,
  }
})
const reqTotal = computed(() => reqStats.value.total)
const reqDone = computed(() => reqStats.value.done)
const reqPct = computed(() => (reqStats.value.total ? Math.round((reqStats.value.done / reqStats.value.total) * 100) : 0))
const reqMissing = computed(() => reqStats.value.missing)

function goStep(id: string) {
  const el = document.getElementById(id)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function locateNextMissing() {
  const first = reqStats.value.missingItems[0]
  if (first) focusFirstMissing(first[0], first[1])
}

const TYPE_LABEL: Record<Type, string> = {
  batch: '一次性发货（批采）',
  dropship: '一件代发',
  simple: '单次简易版',
}
const modeLabel = computed(() => (mode.value === 'renew' ? '续签 / 到期重签' : mode.value === 'new' ? '首次签约' : ''))
const supplierLabel = computed(() => {
  if (mode.value === 'renew') return picked.value?.name || ''
  if (mode.value === 'new') return b.name.trim()
  return ''
})
// 首次签约没有「选供应商」这一步，名字没填前不能提示「未选供应商」
const supplierPlaceholder = computed(() => (mode.value === 'new' ? '新供应商' : '未选供应商'))
const typeLabel = computed(() => TYPE_LABEL[type.value] || '')

const payThreshold = computed(() => {
  const n = parseFloat(String(form.t_pay_threshold || ''))
  return Number.isFinite(n) && n >= 0 ? n : 0
})
const orderAmount = computed(() => parseFloat(String(form.t_order_amount || '').replace(/,/g, '')) || 0)
const belowThreshold = computed(() => !orderAmount.value || orderAmount.value < payThreshold.value)
const effectivePayMode = computed(() => (type.value === 'dropship' || belowThreshold.value ? 'full' : payMode.value))
const payNote = computed(() => {
  if (type.value === 'dropship') return ''
  if (!orderAmount.value) return '先填写本次订单总金额，再选择付款方式。'
  if (belowThreshold.value) {
    return `订单总金额 ${fmt0(orderAmount.value)} 元 ＜ ${fmt0(payThreshold.value)} 元，只能全款。`
  }
  return `订单总金额 ${fmt0(orderAmount.value)} 元 ≥ ${fmt0(payThreshold.value)} 元，可选择预付款方式。`
})

const fmt = (n: number) => n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const fmt0 = (n: number) => n.toLocaleString('zh-CN', { maximumFractionDigits: 0 })

function isReq(key: string): boolean {
  return (REQUIRED[type.value] || []).some(([k]) => k === key)
}

function chooseMode(m: Mode) {
  if (m === mode.value) return
  if (mode.value && hasBData() && !window.confirm('切换签约情况会清空乙方信息和本次金额，继续？')) return
  if (mode.value) {
    picked.value = null
    pickedTip.value = ''
    supName.value = ''
    followCompany.value = true
    clearB()
  }
  mode.value = m
}

function hasBData(): boolean {
  return Object.values(b).some((v) => String(v || '').trim() !== '') ||
    String(form.t_order_amount || '').trim() !== ''
}

function chooseType(t: Type) {
  type.value = t
}

function choosePay(p: 'full' | 'p30' | 'p50') {
  if (p !== 'full' && belowThreshold.value) return
  payMode.value = p
}

watch(belowThreshold, (below) => {
  if (below) payMode.value = 'full'
})
watch(() => a.name, (name) => {
  a.credit_code = PARTY_A_CODES[name] || ''
})
watch(a, () => {
  localStorage.setItem('partyA_v2', JSON.stringify(a))
}, { deep: true })
watch(() => form.t_pay_threshold, () => {
  const n = parseFloat(String(form.t_pay_threshold || ''))
  const v = Number.isFinite(n) && n >= 0 ? n : 0
  localStorage.setItem('payThreshold', String(v))
})
const followCompany = ref(true)
watch([followCompany, () => b.name], ([follow, name]) => {
  if (follow) b.bank_name = name
})

function fillB(s: ArchiveSupplier) {
  followCompany.value = !s.bank_name || s.bank_name === s.name
  b.name = s.name || ''
  b.credit_code = s.credit_code || ''
  b.contact = s.contact || ''
  b.tel = s.tel || ''
  b.email = s.email || ''
  b.wechat = s.wechat || ''
  b.addr = s.addr || ''
  b.bank_name = s.bank_name || s.name || ''
  b.bank_account = s.bank_account || ''
  b.bank_open = s.bank_open || ''
  form.t_order_amount = s.last_order_amount ? String(s.last_order_amount) : ''
}

function clearB() {
  Object.assign(b, {
    name: '', credit_code: '', contact: '', tel: '', email: '', wechat: '', addr: '',
    bank_name: '', bank_account: '', bank_open: '',
  })
  form.t_order_amount = ''
}

function pickSup(name: string) {
  const hit = arch.value.find((s) => s.name === name)
  if (!hit) return
  if (picked.value?.name !== hit.name && hasBData()) {
    if (!window.confirm('选择另一家供应商会覆盖已填的乙方信息，继续？')) {
      supName.value = picked.value?.name || ''
      return
    }
  }
  picked.value = hit
  fillB(hit)
  const ex = expiryMap.value[hit.name]
  if (ex && ex.到期日) {
    const dl = ex.剩余天数
    const txt = dl == null ? '' : dl < 0 ? `已过期 ${-dl} 天` : `剩 ${dl} 天`
    pickedTip.value = `当前合同：${ex.起始日 ? ex.起始日 + ' 至 ' : '至 '}${ex.到期日}（${txt}）${dl != null && dl <= 30 ? '，建议按续签办理' : ''}`
  } else {
    pickedTip.value = ''
  }
}

function collectPayload() {
  return {
    contract_type: type.value,
    remember: mode.value === 'new',
    party_a: { ...a },
    party_b: { ...b },
    sign: { date: form.s_date, years: form.s_years, place: form.s_place },
    terms: {
      tax_rate: form.tax_rate,
      invoice_type: form.invoice_type,
      invoice_days: form.invoice_days,
      pay_days: form.pay_days,
      delivery_days: form.delivery_days,
      reconcile_days: form.reconcile_days,
      invalid_order_pct: form.invalid_order_pct,
      delivery_addr: form.delivery_addr,
      order_amount: String(form.t_order_amount || '').replace(/,/g, '').trim(),
      pay_mode: effectivePayMode.value,
    },
  }
}

function fieldValue(key: string): string {
  if (key.startsWith('b_')) return String((b as Record<string, string>)[key.slice(2)] || '')
  return String((form as Record<string, string>)[key] || '')
}

function focusFirstMissing(key: string, label: string) {
  nextTick(() => {
    const labels = Array.from(document.querySelectorAll('.contract-page label')) as HTMLLabelElement[]
    const target = label.replace(/\s+/g, '')
    for (const el of labels) {
      if ((el.textContent || '').replace(/\s+/g, '').includes(target)) {
        const input = el.closest('.field')?.querySelector('input') as HTMLInputElement | null
        if (input) {
          input.focus()
          input.scrollIntoView({ block: 'center', behavior: 'smooth' })
        }
        return
      }
    }
  })
}

function validate(): boolean {
  if (!b.bank_name.trim() && b.name.trim()) b.bank_name = b.name.trim()
  const missingItems = (REQUIRED[type.value] || []).filter(([k]) => !fieldValue(k).trim())
  const missing = missingItems.map(([, label]) => label)
  if (missing.length) {
    msg.cls = 'err'
    msg.text = '以下必填项还没填（对应模板里的黄色高亮）：' + missing.join('、')
    msg.todo = []
    const first = missingItems[0]
    if (first) focusFirstMissing(first[0], first[1])
    return false
  }
  if (type.value !== 'dropship') {
    const raw = String(form.t_order_amount || '').replace(/,/g, '').trim()
    if (!/^\d+(\.\d{1,2})?$/.test(raw) || parseFloat(raw) <= 0) {
      msg.cls = 'err'
      msg.text = '本次订单总金额请填数字，例如 12500 或 12500.50。'
      msg.todo = []
      return false
    }
  }
  if (type.value === 'batch' && !/^[1-9]\d*$/.test(String(form.s_years || '').trim())) {
    msg.cls = 'err'
    msg.text = '合同期限请填正整数年数，例如 1。'
    msg.todo = []
    return false
  }
  const numFields: [string, string][] = [['t_delivery_days', '交货周期']]
  if (type.value === 'dropship') numFields.push(['t_invoice_days', '开票期限'], ['t_pay_days', '付款期限'])
  const numValues: Record<string, string> = {
    t_delivery_days: String(form.delivery_days || ''),
    t_invoice_days: String(form.invoice_days || ''),
    t_pay_days: String(form.pay_days || ''),
  }
  for (const [key, label] of numFields) {
    if (!/^\d+$/.test(numValues[key].trim())) {
      msg.cls = 'err'
      msg.text = label + '请填数字。'
      msg.todo = []
      return false
    }
  }
  return true
}

async function generate() {
  msg.cls = ''
  msg.text = ''
  msg.todo = []
  if (!mode.value) {
    msg.cls = 'err'
    msg.text = '先在第 1 步选一下：这次是「续签 / 到期重签」还是「首次签约」。'
    return
  }
  if (mode.value === 'renew' && !picked.value) {
    msg.cls = 'err'
    msg.text = '请先选择续签供应商。'
    return
  }
  if (!validate()) return
  generating.value = true
  try {
    const r = await makeContract(collectPayload())
    if (!r.ok) {
      msg.cls = 'err'
      msg.text = '生成失败：' + (r.error || '未知错误')
      return
    }
    msg.cls = 'ok'
    msg.todo = r.todo || []
    const check = '请打开核对：公司名 / 账号 / 开户行 / 税率 / 金额 / 日期。'
    const archived = mode.value === 'new' ? ' 这家供应商的信息已自动存入档案，下次续签直接搜名字就能带出来。' : ''
    if (r.url) {
      msg.text = `已生成 ${r.name || ''}，正在打开保存窗口…`
      const saved = await saveUrl(r.url, r.name || '主合同.docx')
      msg.text = saved.result === 'cancelled'
        ? `已取消保存，文件没有下载。服务端已生成的那份还在：${r.path || r.name || ''}`
        : `${saveText('合同', saved)}${check}${archived}`
    } else {
      msg.text = `已生成 ${r.name || ''}。${check}${archived}`
    }
  } catch (e) {
    msg.cls = 'err'
    msg.text = '连接服务失败：' + (e as Error).message
  } finally {
    generating.value = false
  }
}

async function exportInfo() {
  msg.cls = ''
  msg.text = ''
  msg.todo = []
  if (!b.name.trim()) {
    msg.cls = 'err'
    msg.text = '先填一下乙方公司名，收集表上会带上名字。'
    return
  }
  try {
    const r = await makeInfoSheet(collectPayload())
    if (!r.ok) {
      msg.cls = 'err'
      msg.text = '失败：' + (r.error || '')
      return
    }
    msg.cls = 'ok'
    if (r.url) {
      msg.text = `${r.name || ''} 已生成，正在打开保存窗口…`
      const saved = await saveUrl(r.url, r.name || '供应商信息收集表.docx')
      msg.text = saved.result === 'cancelled'
        ? `已取消保存，文件没有下载。服务端已生成的那份还在：${r.path || r.name || ''}`
        : `${saveText('信息收集表', saved)}直接微信发给对方，让他照着填回来。`
    } else {
      msg.text = `${r.name || ''} 已生成。`
    }
  } catch (e) {
    msg.cls = 'err'
    msg.text = '连接服务失败：' + (e as Error).message
  }
}

async function saveOnly() {
  msg.cls = ''
  msg.text = ''
  msg.todo = []
  if (!b.name.trim()) {
    msg.cls = 'err'
    msg.text = '公司名不能为空。'
    return
  }
  const r = await saveSupplier({ ...b })
  msg.cls = r.ok ? 'ok' : 'err'
  msg.text = r.ok ? '已存入档案。下次在「续签」里搜名字就能自动带出来。' : '保存失败'
  if (r.ok) await loadArchive()
}

async function loadArchive() {
  try {
    const j = await fetchArchive()
    if (!j.ok) return
    arch.value = j.data.suppliers || []
    const pa = (j.data.party_a || {}) as Record<string, string>
    const saved = JSON.parse(localStorage.getItem('partyA_v2') || '{}') as Record<string, string>
    ;(['name', 'credit_code', 'contact', 'tel', 'email', 'addr'] as const).forEach((k) => {
      const v = String(saved[k] || pa[k] || '').trim()
      if (v) (a as Record<string, string>)[k] = v
    })
    if (!a.name) a.name = PARTY_A_DEFAULT
    a.credit_code = PARTY_A_CODES[a.name] || a.credit_code
  } catch {
    /* 档案读不到就不带 */
  }
}

onMounted(async () => {
  await loadArchive()
  try {
    const j = await fetchExpiry()
    if (j.ok) {
      const map: Record<string, ExpiryItem> = {}
      ;(j.data.items || []).forEach((it) => (map[it.供应商] = it))
      expiryMap.value = map
    }
  } catch {
    /* 到期数据读不到就不提示 */
  }
})
</script>

<style scoped>
.contract-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.contract-page .block {
  scroll-margin-top: 186px;
}

/* 步骤条 + 必填进度（预览 .steps-card） */
.steps-card {
  position: sticky;
  top: calc(var(--context-bar-h) + 10px);
  z-index: 19;
  padding: 14px 18px 13px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: 0 10px 26px -20px rgba(15, 23, 42, 0.3);
}

.steps-row {
  display: flex;
  align-items: center;
  overflow-x: auto;
  padding-bottom: 2px;
}

.stp-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex: none;
  padding: 3px 2px;
  border: none;
  border-radius: 8px;
  background: none;
  font-family: inherit;
  white-space: nowrap;
  cursor: pointer;
}

.stp-dot {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  flex: none;
  border: 1.5px solid #e1e8f0;
  border-radius: 50%;
  background: #f1f4f8;
  color: #7a8ba1;
  font-size: 11.5px;
  font-weight: 650;
  transition: all 0.15s;
}

.stp-label {
  font-size: 12.5px;
  font-weight: 500;
  color: #66788e;
}

.stp-item:hover .stp-label {
  color: var(--brand);
}

.stp-item.done .stp-dot {
  border-color: #b7cffa;
  background: var(--brand-tint);
  color: var(--brand);
}

.stp-item.done .stp-label {
  color: #3b4b60;
}

.stp-item.current .stp-dot {
  border-color: var(--brand);
  background: var(--brand);
  color: #fff;
  box-shadow: 0 0 0 4px rgba(37, 99, 235, 0.14);
}

.stp-item.current .stp-label {
  color: var(--brand-strong);
  font-weight: 650;
}

.stp-line {
  flex: 1;
  min-width: 14px;
  height: 1.5px;
  margin: 0 8px;
  border-radius: 2px;
  background: #e3e9f1;
}

.stp-line.done {
  background: #b7cffa;
}

.prog-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-soft);
  flex-wrap: wrap;
}

.prog-text {
  font-size: 12.5px;
  color: #4b5b70;
}

.prog-text b {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-strong);
}

.prog-bar {
  width: 150px;
  height: 6px;
  flex: none;
  border-radius: 99px;
  background: #e9eef5;
  overflow: hidden;
}

.prog-fill {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #60a5fa, #2563eb);
  transition: width 0.25s;
}

.prog-fill.full {
  background: linear-gradient(90deg, #34d399, #16a34a);
}

.prog-missing {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #8a6a2b;
}

.link-btn {
  margin-left: auto;
  padding: 0;
  border: none;
  background: none;
  color: var(--brand);
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 550;
  white-space: nowrap;
  cursor: pointer;
}

.link-btn:hover {
  color: var(--brand-strong);
  text-decoration: underline;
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

.sub {
  font-size: 12px;
  color: var(--text-subtle);
  font-weight: 400;
}

.mode-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

/* 单选卡片：左侧圆点 + 选中描边，和下单页的分段控件读起来是同一套语言 */
.mode-opt {
  position: relative;
  flex: 1;
  min-width: 260px;
  border: 1.5px solid var(--border);
  border-radius: 13px;
  background: #fff;
  padding: 14px 16px 14px 46px;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s, box-shadow 0.15s;
}

.mode-opt::before {
  content: '';
  position: absolute;
  left: 17px;
  top: 17px;
  width: 16px;
  height: 16px;
  box-sizing: border-box;
  border: 1.5px solid #c4d0df;
  border-radius: 50%;
  background: #fff;
}

.mode-opt:hover {
  border-color: #b9cdf3;
  background: #fafcff;
}

.mode-opt.active {
  border-color: var(--brand);
  background: #f5f9ff;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

.mode-opt.active::before {
  border-color: var(--brand);
  background: var(--brand);
  /* 选中用内环表示，不加粗 border：原来 border-width 4px 会把圆点撑大一圈，顶到文字上 */
  box-shadow: inset 0 0 0 3px #fff;
}

.mode-opt .mt {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  font-weight: 650;
  font-size: 14px;
  color: var(--text-strong);
  margin-bottom: 4px;
}

.mode-opt .md {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.55;
}

.tag-new {
  background: var(--danger-tint);
  color: var(--danger-strong);
  border: 1px solid var(--danger-border);
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 999px;
  margin-left: 6px;
}

.tag-old {
  background: var(--success-tint);
  color: var(--success-strong);
  border: 1px solid var(--success-border);
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 999px;
  margin-left: 6px;
}

/* 表单：label 在上、输入框在下（预览 .field 观感） */
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 13px 16px;
}

.grid .full {
  grid-column: 1 / -1;
}

.field {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 5px;
  min-width: 0;
}

.field.full {
  max-width: none;
}

.field label {
  display: flex;
  align-items: center;
  gap: 4px;
  min-height: 18px;
  font-size: 12px;
  font-weight: 500;
  color: #4b5b70;
  text-align: left;
}

.field .el-checkbox,
.field .hint {
  margin-top: 0;
}

.req {
  color: var(--danger);
  font-weight: 700;
}

.grow {
  width: 100%;
}

.narrow {
  max-width: 460px;
}

.hint {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 4px;
  line-height: 1.6;
}

.req-hint {
  color: var(--warning-strong);
  margin-top: 10px;
}

.sec-title {
  grid-column: 1 / -1;
  font-size: 12.5px;
  font-weight: 600;
  color: #4b5b70;
  border-top: 1px dashed var(--border);
  padding-top: 12px;
  margin: 6px 0 0;
}

/* 付款方式：与下单页同一套分段控件观感 */
.pay-modes {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  flex-wrap: wrap;
  margin: 8px 0 6px;
  padding: 3px;
  background: #eff3f8;
  border: 1px solid #e4eaf2;
  border-radius: 10px;
}

.pay-mode {
  position: relative;
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 0 16px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  color: #4b5b70;
  white-space: nowrap;
  cursor: pointer;
  transition: all 0.15s;
}

.pay-mode::before {
  display: none;
}

.pay-mode:hover {
  color: var(--text);
}

.pay-mode.active {
  background: var(--brand);
  color: #fff;
  font-weight: 550;
  box-shadow: 0 2px 6px -1px rgba(37, 99, 235, 0.42);
}

.pay-mode.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-top: 16px;
  flex-wrap: wrap;
}

.todo {
  margin: 8px 0 0 18px;
  color: var(--warning-strong);
  font-size: 13px;
}

.right {
  text-align: right;
}

.tip {
  margin-top: 6px;
  font-weight: 600;
}
</style>
