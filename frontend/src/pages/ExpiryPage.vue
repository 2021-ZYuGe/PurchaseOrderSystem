<template>
  <div class="expiry-page">
    <div class="page-head">
      <div>
        <div class="page-title">合同到期</div>
        <div class="page-sub">按合同正文「本合同期限…自…起至…止」里的到期日计算，剩余天数每天自动更新。早期合同没写期限的会归到「未登记」，可手工补录。</div>
      </div>
    </div>

    <div class="tile-row">
      <div class="stat-tile">
        <span class="st-ico orange"><el-icon><Clock /></el-icon></span>
        <div class="st-body">
          <div class="st-num">{{ statCounts.d3 }}<small>家</small></div>
          <div class="st-label">3 天内到期 · 需要优先处理</div>
        </div>
      </div>
      <div class="stat-tile">
        <span class="st-ico amber"><el-icon><Calendar /></el-icon></span>
        <div class="st-body">
          <div class="st-num">{{ statCounts.d30 }}<small>家</small></div>
          <div class="st-label">30 天内到期 · 建议本月完成续签</div>
        </div>
      </div>
      <div class="stat-tile">
        <span class="st-ico red"><el-icon><Warning /></el-icon></span>
        <div class="st-body">
          <div class="st-num">{{ statCounts.expired }}<small>家</small></div>
          <div class="st-label">已过期 · 单独汇总，不占用提醒列表</div>
        </div>
      </div>
    </div>

    <el-card class="block">
      <template #header>
        <div class="exp-head">
          <span>合同到期预警</span>
          <span class="exp-head-sub">数据截至 {{ data?.today || '—' }}</span>
        </div>
      </template>

      <div class="exp-tools">
        <el-input v-model="search" placeholder="搜索供应商名称…" clearable class="search" />
        <span class="hint">早期合同没写期限的，点「登记」手工补上；登记后续签会自动顶掉旧日期。</span>
      </div>
      <div class="exp-tabs">
        <button
          v-for="t in tabs"
          :key="t.key"
          type="button"
          class="exp-tab"
          :class="{ active: filter === t.key }"
          @click="filter = t.key"
        >
          {{ t.label }}<span class="n">{{ t.count }}</span>
        </button>
      </div>
      <el-table v-if="rows.length" :data="rows" size="small" max-height="620" class="exp-table">
        <el-table-column label="供应商" min-width="240">
          <template #default="{ row }">
            <div class="sup">
              {{ row.供应商 }}
              <span v-if="row.待确认" class="tag pending" title="最近一份合同的正文没有写明期限，系统无法判断是否已续签">需核对</span>
              <div v-if="row.最近签约" class="hint">最近签约 {{ row.最近签约 }}</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="到期日" width="130">
          <template #default="{ row }">
            <span v-if="row.到期日">{{ cnDate(row.到期日) }}</span>
            <span v-else class="hint">未登记</span>
          </template>
        </el-table-column>
        <el-table-column label="剩余" width="120">
          <template #default="{ row }">
            <span :style="{ color: (BUCKET_META[row.档位 || bucketOf(daysLeft(row.到期日))] || BUCKET_META.unknown).color }">
              {{ dayText(row) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="预警" width="110">
          <template #default="{ row }">
            <span
              v-if="(row.档位 || bucketOf(daysLeft(row.到期日))) !== 'unknown'"
              class="tag"
              :style="tagStyle(row.档位 || bucketOf(daysLeft(row.到期日)))"
            >{{ (BUCKET_META[row.档位 || bucketOf(daysLeft(row.到期日))] || BUCKET_META.unknown).label }}</span>
          </template>
        </el-table-column>
        <el-table-column label="合同号 / 来源" width="150">
          <template #default="{ row }">
            <div>{{ row.合同号 || sourceText(row) }}</div>
            <div v-if="row.合同号" class="hint">{{ sourceText(row) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="" width="130">
          <template #default="{ row }">
            <el-button link type="primary" @click="openTerm(row)">{{ row.到期日 ? '修改' : '登记' }}</el-button>
            <a class="renew" href="#/contract" target="_blank" rel="noopener">续签</a>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="这个分类下没有供应商" :image-size="70" />
    </el-card>

    <el-dialog v-model="termVisible" title="登记合同期限" width="440px" append-to-body>
      <div class="term-sub">{{ editing?.供应商 || '' }}</div>
      <div class="term-row"><label>起始日期（可不填）</label><input v-model="termStart" type="date" class="native-date" /></div>
      <div class="term-row"><label>到期日期</label><input v-model="termEnd" type="date" class="native-date" /></div>
      <div class="term-row"><label>备注（可不填）</label><el-input v-model="termNote" placeholder="如：续签待用印 / 按 1 年推算" /></div>
      <div v-if="termMsg" class="term-msg">{{ termMsg }}</div>
      <template #footer>
        <div class="term-actions">
          <el-button v-if="deleteVisible" link type="danger" @click="removeTerm">撤销登记</el-button>
          <el-button @click="termVisible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="submitTerm">保存</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Calendar, Clock, Warning } from '@element-plus/icons-vue'

import { deleteTerm, saveTerm, type ExpiryItem } from '../api/client'
import { useSystem } from '../composables/useSystem'
import { BUCKET_META, bucketOf, cnDate, daysLeft } from '../order/date'

const route = useRoute()
const { expiryData: data, loadExpiry } = useSystem()

const statCounts = computed(() => {
  const c = data.value?.counts || {}
  return {
    d3: c.d3 || 0,
    d30: (c.d3 || 0) + (c.d7 || 0) + (c.d30 || 0),
    expired: c.expired || 0,
  }
})

const filter = ref('all')
const search = ref(String(route.query.q || ''))
const termVisible = ref(false)
const editing = ref<ExpiryItem | null>(null)
const termStart = ref('')
const termEnd = ref('')
const termNote = ref('')
const termMsg = ref('')
const saving = ref(false)

watch(
  () => route.query.q,
  (q) => {
    search.value = String(q || '')
  },
)

const ORDER = ['all', 'expired', 'd3', 'd7', 'd30', 'd90', 'd180', 'ok', 'pending', 'unknown']
const tabs = computed(() => {
  if (!data.value) return []
  const c = data.value.counts || {}
  return ORDER.filter((k) => k === 'all' || k === 'unknown' || (c[k] || 0) > 0).map((k) => ({
    key: k,
    label: k === 'all' ? '全部' : BUCKET_META[k]?.label || k,
    count: k === 'all' ? data.value!.total || 0 : c[k] || 0,
  }))
})

const rows = computed(() => {
  const list = data.value?.items || []
  const q = (search.value || '').trim().toLowerCase().replace(/\s+/g, '')
  return list.filter((it) => {
    if (filter.value !== 'all' && (it.档位 || 'unknown') !== filter.value) return false
    if (q && !(it.供应商 || '').toLowerCase().replace(/\s+/g, '').includes(q)) return false
    return true
  })
})

function dayText(it: ExpiryItem): string {
  if (!it.到期日) return '—'
  const dl = daysLeft(it.到期日)
  if (dl === null) return '—'
  return dl < 0 ? `已过期 ${-dl} 天` : dl === 0 ? '今天到期' : `剩 ${dl} 天`
}

function sourceText(it: ExpiryItem): string {
  if (it.来源 === 'manual') return '手工登记'
  if (it.来源 === 'contract') return '合同正文'
  return it.合同份数 ? '合同未写期限' : '无框架合同'
}

function tagStyle(bucket: string) {
  const meta = BUCKET_META[bucket] || BUCKET_META.unknown
  return { color: meta.color, background: meta.bg }
}

function openTerm(it: ExpiryItem) {
  editing.value = it
  termStart.value = it.起始日 || ''
  termEnd.value = it.到期日 || ''
  termNote.value = it.备注 || ''
  termMsg.value = it.来源 === 'contract' ? '当前到期日读自合同正文。手工登记会取两者中较晚的日期，续签后自动更新。' : ''
  termVisible.value = true
}

const deleteVisible = computed(() => editing.value?.来源 === 'manual')

async function submitTerm() {
  const name = editing.value?.供应商 || ''
  if (!name) return
  if (!termEnd.value) {
    termMsg.value = '请填写到期日期'
    return
  }
  if (termStart.value && termEnd.value < termStart.value) {
    termMsg.value = '到期日期不能早于起始日期'
    return
  }
  saving.value = true
  try {
    const j = await saveTerm({ 供应商: name, 起始日: termStart.value, 到期日: termEnd.value, 备注: termNote.value })
    if (!j.ok) {
      termMsg.value = j.error || '保存失败'
      return
    }
    if (j.overview) data.value = j.overview
    else await loadExpiry()
    termVisible.value = false
  } catch (e) {
    termMsg.value = (e as Error).message
  } finally {
    saving.value = false
  }
}

async function removeTerm() {
  const name = editing.value?.供应商 || ''
  if (!name) return
  if (!window.confirm(`撤销「${name}」的手工期限登记？\n撤销后按合同正文里写的期限计算。`)) return
  try {
    const j = await deleteTerm(name)
    if (!j.ok) {
      termMsg.value = j.error || '撤销失败'
      return
    }
    if (j.overview) data.value = j.overview
    else await loadExpiry()
    termVisible.value = false
  } catch (e) {
    termMsg.value = (e as Error).message
  }
}

onMounted(() => {
  loadExpiry()
})
</script>

<style scoped>
.expiry-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.tile-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.stat-tile {
  display: flex;
  align-items: center;
  gap: 13px;
  min-width: 0;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: #fff;
  box-shadow: var(--shadow);
}

.st-ico {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  flex: none;
  border-radius: 11px;
  font-size: 19px;
}

.st-ico.red {
  background: var(--danger-tint);
  color: var(--danger);
}

.st-ico.amber {
  background: var(--warning-tint);
  color: var(--warning);
}

.st-ico.orange {
  background: #fff1e6;
  color: #c2410c;
}

.st-body {
  min-width: 0;
}

.st-num {
  font-size: 23px;
  font-weight: 700;
  color: var(--text-strong);
  line-height: 1.15;
  letter-spacing: 0.01em;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.st-num small {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-muted);
  margin-left: 3px;
}

.st-label {
  font-size: 12.5px;
  color: var(--text-muted);
  margin-top: 3px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.exp-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.exp-head-sub {
  font-size: 12px;
  color: var(--text-subtle);
  font-weight: 400;
}

.exp-tools {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.search {
  width: 280px;
}

.hint {
  font-size: 12px;
  color: var(--text-muted);
}

/* 分档 tab：预览的分段控件观感，保留九档筛选与数量胶囊 */
.exp-tabs {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  flex-wrap: wrap;
  margin-bottom: 12px;
  padding: 3px;
  background: #eef2f7;
  border: 1px solid #e3e9f1;
  border-radius: 10px;
}

.exp-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 13px;
  border: none;
  border-radius: 8px;
  background: transparent;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 500;
  color: #55657b;
  white-space: nowrap;
  cursor: pointer;
  transition: all 0.15s;
}

.exp-tab:hover {
  color: var(--text);
}

.exp-tab.active {
  background: #fff;
  color: var(--brand-strong);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.1);
}

.exp-tab .n {
  min-width: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #e9eef5;
  color: #8a99ad;
  font-size: 11px;
  font-weight: 600;
  line-height: 17px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.exp-tab.active .n {
  background: var(--brand-tint);
  color: var(--brand);
}

.sup {
  line-height: 1.5;
}

.tag {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.renew {
  margin-left: 8px;
  padding: 2px 6px;
  border-radius: 6px;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 550;
  text-decoration: none;
}

.renew:hover {
  background: var(--brand-tint);
  color: var(--brand-strong);
}

.term-sub {
  font-size: 13px;
  color: var(--text-strong);
  font-weight: 550;
  margin-bottom: 12px;
  word-break: break-all;
}

.term-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.term-row label {
  width: 130px;
  font-size: 12.5px;
  color: var(--text-muted);
}

.term-msg {
  color: var(--warning-strong);
  font-size: 12px;
  line-height: 1.6;
}

.native-date {
  height: 34px;
  padding: 0 10px;
  border: 1px solid var(--border-2);
  border-radius: var(--radius-sm);
  background: #fff;
  font-family: inherit;
  font-size: 13px;
  color: var(--text);
  outline: none;
}

.native-date:focus {
  border-color: var(--brand);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.14);
}

.term-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.term-actions > :first-child {
  margin-right: auto;
}

@media (max-width: 900px) {
  .tile-row {
    grid-template-columns: 1fr;
  }
}
</style>
