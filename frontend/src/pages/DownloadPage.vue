<template>
  <div class="download-page">
    <div class="page-head">
      <div>
        <div class="page-title">合同下载</div>
        <div class="page-sub">从易快报下载合同附件到本机保存目录，下载完成后自动导入合同台账；下载在后台运行，切页不会中断。</div>
      </div>
    </div>

    <el-alert
      v-if="loadError"
      type="error"
      :closable="false"
      :title="loadError"
      show-icon
    />

    <el-card class="block">
      <template #header>易快报链接与保存目录</template>
      <div class="field">
        <div class="field-label">易快报链接</div>
        <el-input
          v-model="urlInput"
          :disabled="running || starting"
          :placeholder="linkPlaceholder"
          clearable
        />
        <div class="hint">
          企业微信里打开易快报 → 底部「我的单据」→ 右上角「...」→ 复制链接，粘贴到上面。
          <template v-if="settings.has_saved_url">已记住上次链接：{{ settings.saved_url_masked }}（留空直接使用）</template>
        </div>
      </div>
      <div class="field">
        <el-checkbox v-model="settings.remember_url" :disabled="running || starting">
          记住上次链接
        </el-checkbox>
        <span class="hint">勾选后写入本机 config/本机.json（不进版本库）；取消勾选并开始一次即清除已保存的链接。</span>
      </div>
      <div class="field">
        <div class="field-label">下载保存目录</div>
        <div class="dir-row">
          <el-input v-model="settings.out_dir" :disabled="running || starting" />
          <el-button :loading="picking" :disabled="running || starting" @click="onPick">
            浏览…
          </el-button>
        </div>
        <div class="hint">
          下载文件存到这里，文件名仍为「单号_原文件名」并追加写入 下载记录.csv。
          若该目录不在合同来源目录里，开始下载时会自动加入。
        </div>
      </div>
    </el-card>

    <el-card class="block">
      <template #header>下载参数</template>
      <div class="form-grid">
        <div class="field">
          <div class="field-label">单据模板</div>
          <el-input v-model="settings.template" :disabled="running || starting" />
        </div>
        <div class="field">
          <div class="field-label">附件关键字</div>
          <el-input
            v-model="settings.keyword"
            :disabled="running || starting"
            placeholder="留空 = 该模板下全部附件"
          />
        </div>
        <div class="field">
          <div class="field-label">单据范围</div>
          <el-select v-model="settings.scope" :disabled="running || starting" class="full">
            <el-option label="全部（在途 + 已完成 + 已支付）" value="all" />
            <el-option label="在途" value="active" />
            <el-option label="已完成 / 已归档" value="done" />
            <el-option label="已支付" value="paid" />
          </el-select>
        </div>
        <div class="field">
          <div class="field-label">起始日期（含）</div>
          <el-input
            v-model="settings.since"
            :disabled="running || starting"
            placeholder="可不填，如 2026-10-01"
          />
        </div>
        <div class="field span-2">
          <div class="field-label">指定单号（补漏用）</div>
          <el-input
            v-model="settings.codes"
            :disabled="running || starting"
            placeholder="可不填，多个用逗号分隔，如 S25013453,S25001779"
          />
        </div>
      </div>

      <el-collapse v-model="advancedOpen" class="advanced">
        <el-collapse-item title="高级参数" name="advanced">
          <div class="form-grid">
            <div class="field">
              <div class="field-label">请求间隔（秒）</div>
              <el-input-number
                v-model="settings.delay"
                :min="0.2"
                :max="60"
                :step="0.1"
                :precision="1"
                :disabled="running || starting"
              />
              <div class="hint">默认 1.0，越大越稳；不建议低于 0.8。</div>
            </div>
            <div class="field">
              <div class="field-label">最多处理张数</div>
              <el-input-number
                v-model="settings.limit"
                :min="0"
                :step="1"
                :precision="0"
                :disabled="running || starting"
              />
              <div class="hint">0 = 不限。</div>
            </div>
            <div class="field">
              <div class="field-label">忽略下载记录重新检查</div>
              <el-switch v-model="settings.refresh" :disabled="running || starting" />
              <div class="hint">默认已完整下好的单据直接跳过；开启后全部重新检查。</div>
            </div>
            <div class="field">
              <div class="field-label">只列清单不下载</div>
              <el-switch v-model="settings.dry_run" :disabled="running || starting" />
              <div class="hint">只查看将要处理哪些单据 / 文件，不写文件。</div>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>

      <div class="actions">
        <el-button
          type="primary"
          :loading="starting"
          :disabled="!canStart"
          @click="onStart"
        >
          <el-icon><VideoPlay /></el-icon> 开始下载
        </el-button>
        <el-button
          :loading="stopping"
          :disabled="!canStop"
          @click="onStop"
        >
          停止下载
        </el-button>
        <span v-if="!canStart && !running && !starting" class="hint warn-text">
          {{ missingStartReason }}
        </span>
        <span v-else class="hint">
          下载在后台运行：切页或关掉浏览器不会中断，重新打开本页可继续看进度。
        </span>
      </div>
    </el-card>

    <el-card v-if="status && status.state !== 'idle'" class="block">
      <template #header>
        <div class="card-head">
          <span>下载进度</span>
          <el-tag :type="stateTagType" size="small">{{ stateText }}</el-tag>
        </div>
      </template>

      <el-progress
        :percentage="progressPercent"
        :status="progressStatus"
        :indeterminate="progressIndeterminate"
        :striped="running && !progressIndeterminate"
        :striped-flow="running && !progressIndeterminate"
        :stroke-width="18"
        :show-text="!progressIndeterminate"
      />
      <div class="stage-line">
        <span class="stage-label">{{ stageLabelText }}</span>
        <span v-if="etaText && running" class="hint">预计剩余：{{ etaText }}</span>
      </div>

      <div class="stat-row">
        <div class="stat-cell"><span>新下载</span><b>{{ status.downloaded }}</b></div>
        <div class="stat-cell"><span>本地已有跳过</span><b>{{ status.skipped_existing }}</b></div>
        <div class="stat-cell"><span>失败</span><b :class="{ 'danger-text': status.failed > 0 }">{{ status.failed }}</b></div>
        <div class="stat-cell"><span>检查单据</span><b>{{ status.detail_done }} / {{ status.detail_total }}</b></div>
        <div class="stat-cell"><span>下载文件</span><b>{{ status.file_done }} / {{ status.file_total }}</b></div>
        <div class="stat-cell"><span>无附件单据</span><b>{{ status.no_attachment }}</b></div>
        <div class="stat-cell"><span>关键字未命中</span><b>{{ status.keyword_skipped }}</b></div>
      </div>

      <div v-if="running && status.stage === 'importing'" class="import-line">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>{{ status.stage_label || '正在导入新合同…' }}</span>
      </div>
      <div
        v-else-if="status.import_state === 'done'"
        class="import-line ok-text"
      >
        自动导入完成：{{ status.import_message }}
      </div>
      <div
        v-else-if="status.import_state === 'error'"
        class="import-line warn-text"
      >
        自动导入未完成：{{ status.import_message }}
      </div>

      <div v-if="status.message" class="final-message" :class="messageTone">
        {{ status.message }}
      </div>

      <div v-if="status.state === 'stopped' || (status.result && status.result.stopped)" class="stopped-actions">
        <span class="hint">已下载的文件会保留在保存目录里；需要入库请前往数据更新页手动点击「立即更新」。</span>
        <RouterLink to="/data"><el-button size="small">前往数据更新页</el-button></RouterLink>
      </div>

      <div v-if="status.result" class="result-block">
        <div class="dir-title">本次结果</div>
        <div class="result-summary">
          <template v-if="status.result.dry_run">只列清单（未下载） · </template>
          目标单据 {{ status.result.targets }} 张 ·
          新下载 {{ status.result.downloaded }} 个 ·
          本地已有跳过 {{ status.result.skipped_existing }} 个 ·
          失败 {{ status.result.failed }} 个 ·
          无附件单据 {{ status.result.no_attachment }} 张 ·
          关键字未命中 {{ status.result.keyword_skipped }} 张
        </div>
        <template v-if="status.result.failed_items.length">
          <div class="dir-title fail-title">失败明细（{{ status.result.failed_items.length }}）</div>
          <ul class="fail-list">
            <li v-for="(item, i) in status.result.failed_items" :key="i">
              <b>{{ item.code || '无单号' }}</b> {{ item.file_name }}：{{ item.error }}
            </li>
          </ul>
          <div class="actions">
            <el-button
              v-if="status.result.failed_codes.length"
              size="small"
              :disabled="running || starting"
              @click="fillFailedCodes"
            >
              把失败单号填入补漏框
            </el-button>
            <span class="hint">补漏时可重新粘贴链接后点击开始；已下好的单据会自动跳过。</span>
          </div>
        </template>
      </div>
    </el-card>

    <el-card v-if="status && status.logs.length" class="block">
      <template #header>
        <div class="card-head">
          <span>运行日志</span>
          <span class="hint">{{ status.logs.length }} 行</span>
        </div>
      </template>
      <pre ref="logBox" class="log-box" @scroll="onLogScroll">{{ status.logs.join('\n') }}</pre>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, VideoPlay } from '@element-plus/icons-vue'

import {
  fetchDownloadSettings,
  fetchDownloadStatus,
  pickContractDirectory,
  startDownload,
  stopDownload,
  type DownloadScope,
  type DownloadSettings,
  type DownloadStatus,
} from '../api/client'
import { useSystem } from '../composables/useSystem'

const { refreshAllStatus } = useSystem()

const loading = ref(true)
const loadError = ref('')
const urlInput = ref('')
const picking = ref(false)
const starting = ref(false)
const stopping = ref(false)
const advancedOpen = ref<string[]>([])
const status = ref<DownloadStatus | null>(null)
const logBox = ref<HTMLElement | null>(null)

const settings = reactive({
  out_dir: '',
  template: '合同审批流程',
  keyword: '合同',
  scope: 'all' as DownloadScope,
  since: '',
  delay: 1.0,
  limit: 0,
  codes: '',
  refresh: false,
  dry_run: false,
  remember_url: false,
  has_saved_url: false,
  saved_url_masked: '',
})

let pollTimer: number | null = null

const running = computed(() => status.value?.state === 'running')
const importing = computed(() => running.value && status.value?.stage === 'importing')

const linkPlaceholder = computed(() =>
  settings.has_saved_url
    ? `已记住上次链接（${settings.saved_url_masked}），留空直接使用`
    : '粘贴易快报页面链接（含 accessToken）',
)

const canStart = computed(
  () =>
    !loading.value &&
    !running.value &&
    !starting.value &&
    !picking.value &&
    !!settings.out_dir.trim() &&
    (!!urlInput.value.trim() || settings.has_saved_url),
)

const canStop = computed(
  () => running.value && !importing.value && !stopping.value && status.value?.state === 'running',
)

const missingStartReason = computed(() => {
  if (!settings.out_dir.trim()) return '请先填写下载保存目录'
  if (!urlInput.value.trim() && !settings.has_saved_url) return '请先粘贴易快报链接'
  return ''
})

const progressPercent = computed(() => {
  const n = Number(status.value?.percent ?? 0)
  return Math.max(0, Math.min(100, Math.round(n)))
})

const progressIndeterminate = computed(() => !!status.value?.indeterminate)

const progressStatus = computed<'success' | 'exception' | 'warning' | undefined>(() => {
  const s = status.value
  if (!s) return undefined
  if (s.state === 'error') return 'exception'
  if (s.state === 'stopped') return 'warning'
  if (s.state === 'done') {
    if (s.import_state === 'error') return 'warning'
    return 'success'
  }
  return undefined
})

const stateTagType = computed<'success' | 'danger' | 'warning' | 'info' | undefined>(() => {
  const s = status.value?.state
  if (s === 'done') return 'success'
  if (s === 'error') return 'danger'
  if (s === 'stopped') return 'warning'
  if (s === 'running') return 'info'
  return undefined
})

const stateText = computed(() => {
  const s = status.value
  if (!s) return ''
  if (s.state === 'running') return importing.value ? '正在导入' : '进行中'
  if (s.state === 'done') return '已完成'
  if (s.state === 'error') return '下载失败'
  if (s.state === 'stopped') return '已停止'
  return s.state
})

const stageLabelText = computed(() => {
  const s = status.value
  if (!s) return ''
  if (s.stage_label) return s.stage_label
  if (s.state === 'running') return s.stage === 'listing' ? '正在读取单据列表…' : '正在处理…'
  return s.message || ''
})

const etaText = computed(() => {
  const sec = status.value?.eta_seconds
  if (sec == null) return ''
  if (sec <= 0) return '即将完成'
  if (sec < 60) return `约 ${sec} 秒`
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `约 ${m} 分 ${s} 秒`
})

const messageTone = computed(() => {
  const s = status.value
  if (!s) return ''
  if (s.state === 'error') return 'danger-text'
  if (s.state === 'stopped' || s.import_state === 'error') return 'warn-text'
  if (s.state === 'done') return 'ok-text'
  return ''
})

function applySettings(data: DownloadSettings): void {
  settings.out_dir = data.out_dir || ''
  settings.template = data.template || '合同审批流程'
  settings.keyword = data.keyword ?? ''
  settings.scope = (data.scope || 'all') as DownloadScope
  settings.since = data.since || ''
  settings.delay = Number(data.delay) || 1.0
  settings.limit = Number(data.limit) || 0
  settings.codes = data.codes || ''
  settings.refresh = !!data.refresh
  settings.dry_run = !!data.dry_run
  settings.remember_url = !!data.remember_url
  settings.has_saved_url = !!data.has_saved_url
  settings.saved_url_masked = data.saved_url_masked || ''
}

async function loadSettings(): Promise<void> {
  const res = await fetchDownloadSettings()
  if (!res.ok) {
    loadError.value = res.message || '读取下载设置失败'
    return
  }
  applySettings(res.data)
}

const autoScroll = ref(true)

function onLogScroll(): void {
  const el = logBox.value
  if (!el) return
  autoScroll.value = el.scrollHeight - el.scrollTop - el.clientHeight < 60
}

watch(
  () => status.value?.logs?.length ?? 0,
  async () => {
    await nextTick()
    const el = logBox.value
    if (el && autoScroll.value) el.scrollTop = el.scrollHeight
  },
)

function stopPolling(): void {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function startPolling(): void {
  stopPolling()
  pollTimer = window.setInterval(() => {
    void pollOnce()
  }, 1000)
}

async function pollOnce(): Promise<void> {
  const res = await fetchDownloadStatus()
  if (!res.ok) return
  const prevState = status.value?.state
  status.value = res.data
  if (res.data.state !== 'running') {
    stopPolling()
    starting.value = false
    if (prevState === 'running') {
      if (res.data.state === 'done') {
        if (res.data.import_state === 'error') {
          ElMessage.warning(res.data.message || '下载完成，但自动导入未完成')
        } else {
          ElMessage.success(res.data.message || '下载完成')
        }
      } else if (res.data.state === 'stopped') {
        ElMessage.info(res.data.message || '下载已停止')
      } else {
        ElMessage.error(res.data.message || res.data.error || '下载失败')
      }
      void refreshAllStatus()
    }
  }
}

async function onPick(): Promise<void> {
  if (running.value || starting.value || picking.value) return
  picking.value = true
  try {
    const res = await pickContractDirectory(settings.out_dir || undefined)
    if (!res.ok) {
      const detail = res.errors.map((e) => e.message).filter(Boolean).join('；')
      const msg = detail ? `${res.message}：${detail}` : res.message
      ElMessage.error(msg)
      return
    }
    if (res.data.path) settings.out_dir = res.data.path
  } finally {
    picking.value = false
  }
}

async function onStart(): Promise<void> {
  if (!canStart.value) return
  starting.value = true
  try {
    const res = await startDownload({
      url: urlInput.value.trim(),
      remember_url: settings.remember_url,
      out_dir: settings.out_dir.trim(),
      template: settings.template.trim(),
      keyword: settings.keyword,
      scope: settings.scope,
      since: settings.since.trim(),
      delay: Number(settings.delay),
      limit: Number(settings.limit),
      codes: settings.codes.trim(),
      refresh: settings.refresh,
      dry_run: settings.dry_run,
    })
    if (!res.ok) {
      const detail = res.errors.map((e) => e.message).filter(Boolean).join('；')
      ElMessage.error(detail ? `${res.message}：${detail}` : res.message || '开始下载失败')
      starting.value = false
      return
    }
    urlInput.value = ''
    loadError.value = ''
    status.value = res.data
    await loadSettings()
    starting.value = false
    autoScroll.value = true
    startPolling()
  } catch (e) {
    ElMessage.error((e as Error).message || '开始下载失败')
    starting.value = false
  }
}

async function onStop(): Promise<void> {
  if (!canStop.value) return
  stopping.value = true
  try {
    const res = await stopDownload()
    if (!res.ok) {
      ElMessage.error(res.message || '停止失败')
      return
    }
    status.value = res.data
  } finally {
    stopping.value = false
  }
}

function fillFailedCodes(): void {
  const codes = status.value?.result?.failed_codes || []
  if (!codes.length) return
  settings.codes = codes.join(',')
  advancedOpen.value = ['advanced']
  ElMessage.success(`已把 ${codes.length} 个单号填入「指定单号」，粘贴或留用已记住链接后重新开始即可补漏`)
}

onMounted(async () => {
  loading.value = true
  try {
    await Promise.all([
      loadSettings(),
      (async () => {
        const res = await fetchDownloadStatus()
        if (res.ok) {
          status.value = res.data
          if (res.data.state === 'running') startPolling()
        }
      })(),
    ])
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  stopPolling()
})
</script>

<style scoped>
.download-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
}

.field:last-child {
  margin-bottom: 0;
}

.field-label {
  font-size: 12px;
  font-weight: 500;
  color: #4b5b70;
}

.hint {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.7;
}

.warn-text {
  color: var(--warning-strong);
}

.ok-text {
  color: var(--success-strong);
}

.danger-text {
  color: var(--danger-strong);
}

.dir-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dir-row .el-input {
  flex: 1;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 16px;
}

.form-grid .span-2 {
  grid-column: span 2;
}

.full {
  width: 100%;
}

.advanced {
  margin-top: 8px;
  border-top: 1px solid var(--border-soft);
  border-bottom: none;
}

.actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 14px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.stage-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 10px;
  flex-wrap: wrap;
}

.stage-label {
  font-size: 13px;
  color: var(--text-strong);
  font-weight: 600;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.stat-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 11px;
  background: #f8fafd;
  border: 1px solid var(--border-soft);
  border-radius: 10px;
}

.stat-cell span {
  font-size: 11.5px;
  color: var(--text-muted);
}

.stat-cell b {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-strong);
  font-variant-numeric: tabular-nums;
}

.stat-cell b.danger-text {
  color: var(--danger-strong);
}

.import-line {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding: 9px 12px;
  border: 1px solid var(--info-border);
  border-radius: 10px;
  background: #f3f7ff;
  color: #28466f;
  font-size: 13px;
}

.import-line.ok-text {
  background: #f1faf4;
  border-color: #cfe9d9;
  color: #1d5534;
}

.import-line.warn-text {
  background: #fff9ee;
  border-color: #f4e2c2;
  color: #6b4a12;
}

.final-message {
  margin-top: 10px;
  font-size: 13px;
  line-height: 1.7;
}

.stopped-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 10px;
  padding: 9px 12px;
  border-radius: 10px;
  background: #fff9ee;
  border: 1px solid #f4e2c2;
  color: #6b4a12;
}

.result-block {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--border-soft);
}

.dir-title {
  font-size: 12px;
  font-weight: 600;
  color: #4b5b70;
  margin-bottom: 4px;
}

.fail-title {
  margin-top: 10px;
  color: var(--danger-strong);
}

.result-summary {
  font-size: 13px;
  line-height: 1.8;
  color: var(--text);
}

.fail-list {
  margin: 4px 0 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text);
  word-break: break-all;
}

.log-box {
  margin: 0;
  max-height: 380px;
  overflow: auto;
  padding: 10px 12px;
  background: #0b1b2b;
  color: #cbd5e1;
  border-radius: 10px;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
