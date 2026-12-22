// 全局数据状态：到期数据、统计数字、合同来源与同步状态。
// 由 App 外壳持有，侧栏、下单页、到期页、数据更新页共用同一份状态。
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import {
  fetchContractStatus,
  fetchExpiry,
  fetchProductCount,
  fetchSuppliers,
  fetchSyncStatus,
  fetchSystemInfo,
  postJson,
  type ExpiryData,
  type Freshness,
  type LegacyPending,
} from '../api/client'

export const expiryData = ref<ExpiryData | null>(null)
export const freshness = ref<Freshness | null>(null)
export const dataDir = ref('')

export const stats = reactive({
  products: 0,
  suppliers: 0,
  contracts: 0,
  updated: '',
})

export const pendingInfo = reactive({
  count: 0,
  unconfigured: false,
  configured: true,
  message: '',
  latest: '',
  latestFile: '',
  sample: [] as string[],
  unavailable: [] as string[],
  checkedDirs: [] as string[],
  imported: 0,
  checkedAt: '',
})

export const syncing = ref(false)
export const syncMessage = ref('')
export const syncError = ref('')
export const statusLoaded = ref(false)
export const countsLoaded = ref(false)

let syncTimer: number | null = null

// 首次配置向导的触发条件：未配置；或已配置但全部目录都不可用（如旧电脑拷来的路径）。
export const needsOnboarding = computed(
  () =>
    pendingInfo.unconfigured ||
    (pendingInfo.configured && pendingInfo.checkedDirs.length === 0 && pendingInfo.unavailable.length > 0),
)

export const expiryBadgeCount = computed(() => {
  const c = expiryData.value?.counts || {}
  return (c.d3 || 0) + (c.d7 || 0) + (c.d30 || 0)
})

export const hasExpiryAlert = computed(() => {
  const c = expiryData.value?.counts || {}
  return (c.expired || 0) + (c.d3 || 0) + (c.d7 || 0) + (c.d30 || 0) + (c.d90 || 0) > 0
})

export async function loadExpiry(): Promise<void> {
  try {
    const j = await fetchExpiry()
    if (j.ok) expiryData.value = j.data
  } catch {
    /* 到期数据读不到就不显示 */
  }
}

export async function refreshStatus(): Promise<void> {
  try {
    const st = await fetchContractStatus()
    if (st.ok && st.data) {
      freshness.value = st.data.freshness || null
      // /api/contract_status 沿用旧接口，freshness 里是中文键；兼容英文键与中文键两种形态
      const f = (st.data.freshness || {}) as unknown as Record<string, unknown>
      const contracts = f.contract_records ?? f.合同记录
      if (contracts != null) stats.contracts = Number(contracts) || 0
      const updated = f.data_updated_at ?? f.数据更新时间
      if (updated != null) stats.updated = String(updated).slice(0, 10)
      const imported = f.imported_files ?? f.已收录文件
      const p = (st.data.pending || {}) as LegacyPending
      pendingInfo.count = p.待导入数量 ?? p.pending_count ?? 0
      pendingInfo.unconfigured = !!p.未配置
      pendingInfo.configured = p.已配置 ?? p.configured ?? true
      pendingInfo.message = p.配置说明 || p.message || ''
      pendingInfo.latest = p.最新日期 || p.latest_date || ''
      pendingInfo.latestFile = p.最新文件 || p.latest_file || ''
      pendingInfo.sample = p.待导入样例 || p.sample || []
      pendingInfo.unavailable = p.不可用目录 || p.unusable_dirs || []
      pendingInfo.checkedDirs = p.已检查目录 || p.dirs || []
      pendingInfo.imported = Number(imported ?? 0) || 0
      pendingInfo.checkedAt = p.检查时间 || p.checked_at || ''
    }
  } catch {
    /* 新鲜度读不到就留空 */
  } finally {
    statusLoaded.value = true
  }
}

async function refreshCounts(): Promise<void> {
  try {
    const [pr, su] = await Promise.all([fetchProductCount(), fetchSuppliers(1)])
    stats.products = pr.total || 0
    stats.suppliers = su.total || 0
  } catch {
    /* 统计失败时保持原值 */
  } finally {
    countsLoaded.value = true
  }
}

async function refreshInfo(): Promise<void> {
  try {
    const info = await fetchSystemInfo()
    dataDir.value = info.data_dir || ''
  } catch {
    /* 后端未就绪时不显示数据目录 */
  }
}

export async function refreshAllStatus(): Promise<void> {
  await Promise.allSettled([refreshCounts(), refreshStatus(), loadExpiry(), refreshInfo()])
}

export type SyncOutcome = { ok: boolean; message: string }

export interface StartSyncOptions {
  /** 同步完成后是否自动刷新页面（数据更新页保持旧行为；首次向导自己处理进入系统） */
  reloadOnDone?: boolean
  /** 同步流程结束（成功或失败）时回调，首次向导用它串联多批导入 */
  onFinished?: (outcome: SyncOutcome) => void
}

export async function startSync(options: StartSyncOptions = {}): Promise<void> {
  const { reloadOnDone = true, onFinished } = options
  if (syncing.value) {
    onFinished?.({ ok: false, message: '正在更新中，请稍候' })
    return
  }
  syncing.value = true
  syncError.value = ''
  syncMessage.value = '正在检查合同来源目录…'
  let finished = false
  const finish = (outcome: SyncOutcome) => {
    if (finished) return
    finished = true
    syncing.value = false
    syncMessage.value = ''
    if (outcome.ok) {
      syncError.value = ''
      ElMessage.success(outcome.message)
      onFinished?.(outcome)
      if (reloadOnDone) setTimeout(() => location.reload(), 700)
    } else {
      syncError.value = outcome.message
      ElMessage.error(outcome.message)
      onFinished?.(outcome)
    }
  }
  try {
    const r = await postJson<{ ok: boolean; error?: string; total?: number }>('/api/sync_contracts', {})
    if (!r.ok) {
      finish({ ok: false, message: r.error || '没有检测到需要导入的新合同' })
      return
    }
    syncMessage.value = r.total
      ? `正在解析 ${r.total} 份合同…`
      : '没有待导入的 .docx 合同，正在核对旧版 .doc…'
    if (syncTimer) window.clearInterval(syncTimer)
    syncTimer = window.setInterval(async () => {
      try {
        const st = await fetchSyncStatus()
        const d = st.data || { state: '', message: '' }
        if (d.message) syncMessage.value = d.message
        if (d.state === 'done') {
          if (syncTimer) window.clearInterval(syncTimer)
          syncTimer = null
          finish({ ok: true, message: d.message || '更新完成' })
        } else if (d.state === 'error') {
          if (syncTimer) window.clearInterval(syncTimer)
          syncTimer = null
          finish({ ok: false, message: d.message || '更新失败' })
        }
      } catch {
        /* 网络抖动下一轮再试 */
      }
    }, 1500)
  } catch (e) {
    finish({ ok: false, message: (e as Error).message || '更新失败' })
  }
}

export function useSystem() {
  return {
    expiryData,
    freshness,
    dataDir,
    stats,
    pendingInfo,
    syncing,
    syncMessage,
    syncError,
    statusLoaded,
    countsLoaded,
    needsOnboarding,
    expiryBadgeCount,
    hasExpiryAlert,
    loadExpiry,
    refreshStatus,
    refreshAllStatus,
    startSync,
  }
}
