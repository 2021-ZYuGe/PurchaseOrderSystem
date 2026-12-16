<template>
  <div class="data-page">
    <el-card class="block">
      <template #header>数据概况</template>
      <div class="stat-grid">
        <div class="stat-card">
          <div class="stat-label">产品库</div>
          <div class="stat-num">{{ stats.products }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">供应商</div>
          <div class="stat-num">{{ stats.suppliers }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">合同台账</div>
          <div class="stat-num">{{ stats.contracts }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">数据更新</div>
          <div class="stat-num stat-date">{{ stats.updated || '—' }}</div>
        </div>
      </div>
    </el-card>

    <el-card class="block">
      <template #header>合同来源目录</template>
      <div v-if="loadingSources" class="hint">
        <el-icon class="is-loading"><Loading /></el-icon> 正在读取当前目录…
      </div>
      <template v-else>
        <div v-if="isUnconfigured" class="warn-box">
          <div class="warn-title">未配置合同目录</div>
          <div>请在下方添加至少一个合同文件夹并点击保存；也可手工编辑 config/本机.json 的 contract_sources。</div>
        </div>
        <div class="dir-editor">
          <div v-for="(row, i) in draftSources" :key="i" class="dir-row-wrap">
            <div class="dir-row">
              <el-input
                v-model="draftSources[i]"
                :disabled="editorDisabled"
                placeholder="例如 C:\Users\...\合同下载"
                @input="clearMessages()"
              />
              <span v-if="isUnavailableRow(i)" class="dir-tag warn-text">不可用</span>
              <el-button :disabled="editorDisabled" @click="removeRow(i)">移除</el-button>
            </div>
            <div v-if="rowErrors[i]" class="row-error">{{ rowErrors[i] }}</div>
          </div>
          <div v-if="!draftSources.length" class="hint">还没有合同目录，请点击「添加目录」或「浏览…」。</div>
          <div v-if="!hasAnySource" class="hint warn-text">至少保留一个合同目录后才能保存。</div>
          <div class="dir-tools">
            <el-button :disabled="editorDisabled" @click="addRow">添加目录</el-button>
            <el-button :loading="picking" :disabled="editorDisabled" @click="onPick">浏览…</el-button>
            <span class="hint">从本机选择文件夹，选中后追加到列表末尾</span>
          </div>
          <div v-if="globalError" class="warn-text dir-global-error">{{ globalError }}</div>
          <div v-if="pendingInfo.unavailable.length" class="dir-block">
            <div class="dir-title warn-text">不可用目录</div>
            <ul class="dir-list">
              <li v-for="d in pendingInfo.unavailable" :key="d">{{ d }}</li>
            </ul>
          </div>
          <div class="actions">
            <el-button type="primary" :loading="saving" :disabled="!canSave" @click="onSave">保存</el-button>
            <el-button :disabled="!dirty || busy" @click="onCancel">取消</el-button>
            <el-button :loading="syncing" :disabled="!canUpdate" @click="onSyncButton">立即更新</el-button>
            <span class="hint">保存后立即生效并自动检查更新；未保存的修改切换页面前会确认。</span>
          </div>
          <div v-if="syncError" class="warn-text">更新失败：{{ syncError }}</div>
        </div>
      </template>
    </el-card>

    <el-card class="block">
      <template #header>待导入合同</template>
      <template v-if="isUnconfigured">
        <div class="hint">合同来源目录未配置，无法检查新合同。请先在上方「合同来源目录」添加并保存目录。</div>
      </template>
      <template v-else>
        <div v-if="pendingInfo.count > 0" class="pending-block">
          <div class="pending-main">
            发现 <b>{{ pendingInfo.count }}</b> 份新合同还没导入<template v-if="pendingInfo.latest">（最新 {{ String(pendingInfo.latest).slice(0, 10) }}）</template>
          </div>
          <div v-if="pendingInfo.sample.length" class="sample-block">
            <div class="dir-title">待导入样例</div>
            <ul class="dir-list">
              <li v-for="s in pendingInfo.sample" :key="s">{{ s }}</li>
            </ul>
          </div>
        </div>
        <div v-else-if="pendingInfo.unavailable.length" class="pending-main warn-text">
          合同来源目录不可连接，无法检查新合同。
        </div>
        <div v-else class="pending-main ok-text">已核对合同来源目录，没有未导入的新合同。</div>

        <div v-if="pendingInfo.checkedAt" class="hint">
          检查时间：{{ pendingInfo.checkedAt }} · 已收录 {{ pendingInfo.imported }} 个文件
        </div>
      </template>

      <div v-if="syncing || syncMessage" class="sync-progress">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>{{ syncMessage || '正在更新…' }}</span>
      </div>
      <div v-if="syncError" class="warn-text">更新失败：{{ syncError }}</div>

      <div class="actions">
        <el-button type="primary" :loading="syncing" :disabled="!canUpdate" @click="onSyncButton">
          立即更新
        </el-button>
        <span class="hint">更新会扫描全部合同来源目录、导入新合同，并补录旧版 .doc 合同的日期/期限；完成后页面自动刷新并恢复当前选中的供应商。</span>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'

import {
  fetchContractSources,
  pickContractDirectory,
  saveContractSources,
} from '../api/client'
import { useSystem } from '../composables/useSystem'

const {
  stats,
  pendingInfo,
  syncing,
  syncMessage,
  syncError,
  startSync,
  refreshAllStatus,
} = useSystem()

const savedSources = ref<string[]>([])
const draftSources = ref<string[]>([])
const loadingSources = ref(true)
const sourcesLoaded = ref(false)
const saving = ref(false)
const picking = ref(false)
const globalError = ref('')
const rowErrors = ref<Record<number, string>>({})

const dirty = computed(
  () =>
    draftSources.value.length !== savedSources.value.length ||
    draftSources.value.some((v, i) => v !== savedSources.value[i]),
)
const hasAnySource = computed(() => draftSources.value.some((s) => s.trim()))
const busy = computed(() => syncing.value || saving.value || picking.value)
const editorDisabled = computed(() => busy.value)
const canSave = computed(() => dirty.value && !busy.value && hasAnySource.value)
const isUnconfigured = computed(
  () => pendingInfo.unconfigured || (sourcesLoaded.value && savedSources.value.length === 0),
)
const canUpdate = computed(
  () =>
    !syncing.value &&
    !saving.value &&
    !picking.value &&
    sourcesLoaded.value &&
    savedSources.value.length > 0 &&
    !pendingInfo.unconfigured,
)

function dirKey(raw: string): string {
  return raw
    .trim()
    .replace(/\//g, '\\')
    .replace(/\\+$/, '')
    .toLowerCase()
}

const unavailableKeys = computed(() => new Set(pendingInfo.unavailable.map((d) => dirKey(d))))

function isUnavailableRow(i: number): boolean {
  const key = dirKey(draftSources.value[i] || '')
  return !!key && unavailableKeys.value.has(key)
}

function clearMessages(): void {
  globalError.value = ''
  rowErrors.value = {}
}

function addRow(): void {
  if (editorDisabled.value) return
  draftSources.value.push('')
  clearMessages()
}

function removeRow(i: number): void {
  if (editorDisabled.value) return
  draftSources.value.splice(i, 1)
  clearMessages()
}

async function loadSources(): Promise<void> {
  loadingSources.value = true
  try {
    const res = await fetchContractSources()
    if (!res.ok) {
      globalError.value = res.message || '读取合同来源目录失败'
      return
    }
    savedSources.value = [...(res.data.sources || [])]
    draftSources.value = [...(res.data.sources || [])]
    sourcesLoaded.value = true
  } finally {
    loadingSources.value = false
  }
}

async function onPick(): Promise<void> {
  if (editorDisabled.value) return
  picking.value = true
  clearMessages()
  try {
    const last = draftSources.value.length
      ? draftSources.value[draftSources.value.length - 1]
      : undefined
    const res = await pickContractDirectory(last)
    if (!res.ok) {
      const detail = res.errors
        .map((e) => e.message)
        .filter(Boolean)
        .join('；')
      globalError.value = detail ? `${res.message}：${detail}` : res.message
      ElMessage.error(globalError.value)
      return
    }
    const picked = res.data.path
    if (!picked) return
    const key = dirKey(picked)
    if (draftSources.value.some((s) => dirKey(s) === key)) {
      globalError.value = '该目录已在列表中'
      ElMessage.warning(globalError.value)
      return
    }
    draftSources.value.push(picked)
  } finally {
    picking.value = false
  }
}

async function onSave(): Promise<void> {
  if (!canSave.value) return
  saving.value = true
  clearMessages()
  try {
    const res = await saveContractSources([...draftSources.value])
    if (!res.ok) {
      const errs: Record<number, string> = {}
      const rest: string[] = []
      for (const e of res.errors) {
        if (
          typeof e.index === 'number' &&
          e.index >= 0 &&
          e.index < draftSources.value.length
        ) {
          errs[e.index] = e.message || '校验未通过'
        } else if (e.message) {
          rest.push(e.message)
        }
      }
      rowErrors.value = errs
      globalError.value = rest.length ? rest.join('；') : res.message || '保存失败'
      ElMessage.error(globalError.value)
      return
    }
    savedSources.value = [...(res.data.sources || [])]
    draftSources.value = [...(res.data.sources || [])]
    clearMessages()
    ElMessage.success('目录已保存')
    await startSync()
  } finally {
    saving.value = false
  }
}

function onCancel(): void {
  if (busy.value) return
  draftSources.value = [...savedSources.value]
  clearMessages()
}

function onSyncButton(): void {
  if (!canUpdate.value) return
  void startSync()
}

function handleBeforeUnload(e: BeforeUnloadEvent): void {
  if (!dirty.value) return
  e.preventDefault()
  e.returnValue = ''
}

onBeforeRouteLeave(async () => {
  if (!dirty.value) return true
  try {
    await ElMessageBox.confirm('目录有未保存的修改，确定离开？', '未保存的修改', {
      confirmButtonText: '离开',
      cancelButtonText: '取消',
      type: 'warning',
    })
    return true
  } catch {
    return false
  }
})

onMounted(() => {
  window.addEventListener('beforeunload', handleBeforeUnload)
  refreshAllStatus()
  loadSources()
})

onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', handleBeforeUnload)
})
</script>

<style scoped>
.data-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
}

.stat-card {
  background: var(--surface-sunken);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 12px 14px;
}

.stat-label {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.stat-num {
  font-size: 22px;
  font-weight: 600;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  line-height: 1.3;
}

.stat-date {
  font-size: 18px;
}

.hint {
  font-size: 12px;
  color: var(--text-subtle);
  line-height: 1.7;
}

.warn-text {
  color: var(--warning);
}

.ok-text {
  color: var(--success);
}

.dir-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dir-row-wrap {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.dir-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dir-row .el-input {
  flex: 1;
}

.dir-tag {
  font-size: 12px;
  white-space: nowrap;
}

.row-error {
  color: var(--danger);
  font-size: 12px;
  line-height: 1.6;
  padding-left: 2px;
}

.dir-tools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.dir-global-error {
  font-size: 13px;
  line-height: 1.7;
}

.dir-block {
  margin-bottom: 10px;
}

.dir-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.dir-list {
  margin: 0;
  padding-left: 18px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.8;
  word-break: break-all;
}

.warn-box {
  background: var(--warning-tint);
  border: 1px solid var(--warning-border);
  border-radius: var(--radius-sm);
  padding: 10px 12px;
  color: var(--warning-strong);
  font-size: 13px;
  line-height: 1.7;
  margin-bottom: 10px;
}

.warn-title {
  font-weight: 600;
  margin-bottom: 2px;
}

.pending-block {
  margin-bottom: 8px;
}

.pending-main {
  font-size: 13px;
  line-height: 1.8;
}

.sample-block {
  margin-top: 8px;
}

.sync-progress {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 0;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--brand-tint);
  color: var(--brand-strong);
  font-size: 13px;
}

.actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 12px;
}
</style>
