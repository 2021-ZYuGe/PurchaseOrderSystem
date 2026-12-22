<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="620px"
    align-center
    append-to-body
    :show-close="false"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
    class="onboarding-dialog"
  >
    <div v-if="loadingSources" class="ob-loading">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>正在读取当前配置…</span>
    </div>

    <template v-else-if="step === 'config'">
      <div v-if="sourcesLoaded && unavailableCount > 0" class="warn-box">
        <div class="warn-title">旧路径在本机不可用</div>
        <div>
          当前配置里有 {{ unavailableCount }} 个目录在本机不存在或不可访问（可能是从其他电脑拷过来的路径）。
          请改成当前电脑上实际存放合同文件的文件夹。
        </div>
      </div>
      <p class="ob-desc">{{ introText }}</p>

      <div class="dir-editor">
        <div v-for="(row, i) in draftSources" :key="i" class="dir-row-wrap">
          <div class="dir-row">
            <el-input
              v-model="draftSources[i]"
              :disabled="busyEditor"
              :placeholder="CONTRACT_PATH_PLACEHOLDER"
              @input="resetMessages()"
            />
            <span v-if="isUnavailableRow(i)" class="dir-tag">不可用</span>
            <el-button :disabled="busyEditor" @click="removeRow(i)">移除</el-button>
          </div>
          <div v-if="rowErrors[i]" class="row-error">{{ rowErrors[i] }}</div>
        </div>
        <div v-if="!draftSources.length" class="hint">还没有合同目录，请点击「添加目录」。</div>

        <div class="dir-tools">
          <el-button :disabled="busyEditor" @click="addRow">添加目录</el-button>
          <el-button :loading="picking" :disabled="busyEditor" @click="onPick">浏览…</el-button>
          <el-button v-if="hasAnySource" link type="primary" :disabled="busyEditor" @click="clearRows">
            清空重填
          </el-button>
          <span class="hint">也可以直接输入或粘贴本机文件夹路径</span>
        </div>

        <div v-if="globalError" class="dir-global-error">
          {{ globalError }}
          <el-button v-if="!sourcesLoaded" link type="primary" @click="prepare">重新读取</el-button>
        </div>
      </div>

      <div v-if="stats.contracts === 0" class="ob-note">
        本机数据库为空：保存后会从合同目录重建，首次导入需要解析全部合同，可能要几分钟，请保持页面打开。
      </div>
    </template>

    <template v-else>
      <div class="ob-import">
        <template v-if="importRunning">
          <div class="ob-progress">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>{{ progressText }}</span>
          </div>
          <div v-if="batchNo > 1" class="hint">正在导入第 {{ batchNo }} 批（合同较多时会自动分批继续）</div>
          <div v-if="firstImportEmpty" class="ob-note">
            本机数据库为空：首次导入需要解析全部合同，可能要几分钟，请保持页面打开。
          </div>
        </template>
        <template v-else-if="importError">
          <div class="ob-error">导入失败：{{ importError }}</div>
          <p class="ob-desc">可以重试导入；如果合同目录不对，也可以返回重新选择目录。</p>
        </template>
        <template v-else>
          <div class="ob-success">导入完成</div>
          <p class="ob-desc">{{ importSummary || '合同已导入完成。' }}</p>
          <p class="ob-desc">点击「进入系统」刷新页面，开始使用本机数据。</p>
        </template>
      </div>
    </template>

    <template #footer>
      <template v-if="step === 'config'">
        <el-button :disabled="saving" @click="skipOnboarding">稍后再说</el-button>
        <el-button type="primary" :loading="saving" :disabled="!canSave" @click="onSave">保存并导入</el-button>
      </template>
      <template v-else-if="importRunning">
        <span class="hint ob-foot-hint">正在导入合同，请稍候…</span>
      </template>
      <template v-else-if="importError">
        <el-button @click="skipOnboarding">稍后再说</el-button>
        <el-button @click="backToConfig">重新选择目录</el-button>
        <el-button type="primary" @click="retryImport">重试导入</el-button>
      </template>
      <template v-else>
        <el-button type="primary" @click="enterSystem">进入系统</el-button>
      </template>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'

import {
  fetchContractSources,
  pickContractDirectory,
  saveContractSources,
} from '../api/client'
import { closeOnboarding, onboardingVisible, skipOnboarding } from '../composables/onboarding'
import {
  pendingInfo,
  refreshAllStatus,
  startSync,
  stats,
  syncMessage,
  type SyncOutcome,
} from '../composables/useSystem'
import { CONTRACT_PATH_PLACEHOLDER } from '../platform'

type Step = 'config' | 'import'

const visible = computed({
  get: () => onboardingVisible.value,
  set: (v: boolean) => {
    onboardingVisible.value = v
  },
})

const step = ref<Step>('config')
const loadingSources = ref(false)
const sourcesLoaded = ref(false)
const savedSources = ref<string[]>([])
const draftSources = ref<string[]>([])
const saving = ref(false)
const picking = ref(false)
const globalError = ref('')
const rowErrors = ref<Record<number, string>>({})

const importRunning = ref(false)
const importError = ref('')
const importSummary = ref('')
const importProgress = ref('')
const batchNo = ref(1)
const firstImportEmpty = ref(false)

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

const unavailableCount = computed(
  () =>
    savedSources.value.filter((s) => {
      const key = dirKey(s)
      return !!key && unavailableKeys.value.has(key)
    }).length,
)

const hasAnySource = computed(() => draftSources.value.some((s) => s.trim()))
const busyEditor = computed(() => saving.value || picking.value || importRunning.value)
const canSave = computed(
  () =>
    sourcesLoaded.value &&
    hasAnySource.value &&
    !saving.value &&
    !picking.value &&
    !importRunning.value &&
    !loadingSources.value,
)

const dialogTitle = computed(() => (step.value === 'config' ? '设置本机合同目录' : '导入合同'))

const introText = computed(() => {
  if (savedSources.value.length === 0) {
    return '请选择本机存放合同文件的文件夹（可以添加多个）。保存后立即生效，系统会自动导入合同并建立本机数据。'
  }
  if (unavailableCount.value > 0) {
    return '请把下面不可用的旧路径改成当前电脑上实际存放合同文件的文件夹，保存后系统会自动导入合同。'
  }
  return '请确认本机合同目录；保存后系统会自动导入合同。'
})

const progressText = computed(() => syncMessage.value || importProgress.value || '正在导入合同…')

function resetMessages(): void {
  globalError.value = ''
  rowErrors.value = {}
}

async function prepare(): Promise<void> {
  step.value = 'config'
  loadingSources.value = true
  sourcesLoaded.value = false
  saving.value = false
  picking.value = false
  importRunning.value = false
  importError.value = ''
  importSummary.value = ''
  importProgress.value = ''
  batchNo.value = 1
  firstImportEmpty.value = stats.contracts === 0
  resetMessages()
  try {
    const res = await fetchContractSources()
    if (!res.ok) {
      savedSources.value = []
      draftSources.value = []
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

function addRow(): void {
  if (busyEditor.value) return
  draftSources.value.push('')
  resetMessages()
}

function removeRow(i: number): void {
  if (busyEditor.value) return
  draftSources.value.splice(i, 1)
  resetMessages()
}

function clearRows(): void {
  if (busyEditor.value) return
  draftSources.value = ['']
  resetMessages()
}

async function onPick(): Promise<void> {
  if (busyEditor.value) return
  picking.value = true
  resetMessages()
  try {
    const nonEmpty = draftSources.value.filter((s) => s.trim())
    const last = nonEmpty.length ? nonEmpty[nonEmpty.length - 1] : undefined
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
    const emptyIndex = draftSources.value.findIndex((s) => !s.trim())
    if (emptyIndex >= 0) draftSources.value[emptyIndex] = picked
    else draftSources.value.push(picked)
  } finally {
    picking.value = false
  }
}

async function onSave(): Promise<void> {
  if (!canSave.value) return
  saving.value = true
  resetMessages()
  let saved = false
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
    draftSources.value = [...savedSources.value]
    resetMessages()
    firstImportEmpty.value = stats.contracts === 0
    saved = true
    ElMessage.success('目录已保存，开始导入合同')
  } finally {
    saving.value = false
  }
  if (!saved) return
  await runImportFlow()
}

function runSyncOnce(): Promise<SyncOutcome> {
  return new Promise((resolve) => {
    startSync({ reloadOnDone: false, onFinished: (outcome) => resolve(outcome) }).catch((e) => {
      resolve({ ok: false, message: (e as Error).message || '导入失败' })
    })
  })
}

async function runImportFlow(): Promise<void> {
  step.value = 'import'
  importRunning.value = true
  importError.value = ''
  importSummary.value = ''
  importProgress.value = '正在检查并导入合同…'
  batchNo.value = 1
  try {
    for (let round = 1; round <= 20; round += 1) {
      batchNo.value = round
      if (round > 1) {
        importProgress.value = `还有 ${pendingInfo.count} 份待导入，正在继续第 ${round} 批…`
      }
      const outcome = await runSyncOnce()
      if (!outcome.ok) {
        importError.value = outcome.message || '导入失败'
        return
      }
      const message = outcome.message || '导入完成'
      await refreshAllStatus()
      if (pendingInfo.count <= 0) {
        importSummary.value = round > 1 ? `${message}（共分 ${round} 批）` : message
        return
      }
    }
    importError.value = `已导入 20 批，仍有 ${pendingInfo.count} 份待导入，请在「数据更新」页继续更新`
  } finally {
    importRunning.value = false
  }
}

function retryImport(): void {
  if (!importRunning.value) void runImportFlow()
}

function backToConfig(): void {
  if (importRunning.value) return
  step.value = 'config'
  importError.value = ''
  importSummary.value = ''
  resetMessages()
  draftSources.value = [...savedSources.value]
  void refreshAllStatus()
}

function enterSystem(): void {
  closeOnboarding()
  location.reload()
}

watch(
  onboardingVisible,
  (open) => {
    if (open) void prepare()
  },
  { immediate: true },
)
</script>

<style scoped>
.ob-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 0;
  color: var(--text-muted);
  font-size: 13px;
}

.ob-desc {
  margin: 0 0 12px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.75;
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
  padding: 8px 10px;
  background: #fbfcfe;
  border: 1px solid var(--border-soft);
  border-radius: 11px;
}

.dir-row .el-input {
  flex: 1;
}

.dir-tag {
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--danger-tint);
  border: 1px solid var(--danger-border);
  color: var(--danger-strong);
}

.row-error {
  color: var(--danger-strong);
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

.hint {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.7;
}

.dir-global-error {
  color: var(--danger-strong);
  font-size: 13px;
  line-height: 1.7;
}

.warn-box {
  background: #fff9ee;
  border: 1px solid #f4e2c2;
  border-radius: 10px;
  padding: 10px 12px;
  color: #6b4a12;
  font-size: 13px;
  line-height: 1.7;
  margin-bottom: 12px;
}

.warn-title {
  font-weight: 600;
  margin-bottom: 2px;
}

.ob-note {
  margin-top: 12px;
  padding: 9px 12px;
  border-radius: 10px;
  background: var(--info-tint);
  border: 1px solid var(--info-border);
  color: var(--info-strong);
  font-size: 12.5px;
  line-height: 1.7;
}

.ob-import {
  padding: 4px 0 2px;
}

.ob-progress {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
  border-radius: 10px;
  background: var(--info-tint);
  border: 1px solid var(--info-border);
  color: var(--info-strong);
  font-size: 13px;
}

.ob-error {
  padding: 10px 12px;
  margin-bottom: 10px;
  border-radius: 10px;
  background: var(--danger-tint);
  border: 1px solid var(--danger-border);
  color: var(--danger-strong);
  font-size: 13px;
  line-height: 1.7;
  word-break: break-word;
}

.ob-success {
  margin-bottom: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--success-tint);
  border: 1px solid var(--success-border);
  color: var(--success-strong);
  font-size: 14px;
  font-weight: 650;
}

.ob-foot-hint {
  padding-right: 4px;
}
</style>
