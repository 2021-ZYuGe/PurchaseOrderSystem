// 后端 JSON 客户端 + 生成的契约类型。
import type { components } from '../types/api'

export type Supplier = components['schemas']['Supplier']
export type Product = components['schemas']['Product']
export type SupplierList = components['schemas']['SupplierList']
export type ProductList = components['schemas']['ProductList']
export type SupplierProfile = components['schemas']['SupplierProfile']
export type SupplierUpdateRequest = components['schemas']['SupplierUpdateRequest']
export type SupplierUpdateResult = components['schemas']['SupplierUpdateResult']
export type ProductFacets = components['schemas']['ProductFacets']
export type ProductUpdateRequest = components['schemas']['ProductUpdateRequest']
export type ProductUpdateResult = components['schemas']['ProductUpdateResult']
export type ContractRecord = components['schemas']['ContractRecord']
export type ContractList = components['schemas']['ContractList']
export type Freshness = components['schemas']['Freshness']
export type SystemInfo = components['schemas']['SystemInfo']
export type SyncPending = components['schemas']['SyncPending']
export type ContractSourcesState = components['schemas']['ContractSourcesState']
export type ContractSourcesUpdate = components['schemas']['ContractSourcesUpdate']
export type PickedDirectory = components['schemas']['PickedDirectory']
export type LegacyPending = SyncPending & {
  未配置?: boolean
  配置说明?: string
  已配置?: boolean
  待导入数量?: number
  最新日期?: string
  最新文件?: string
  待导入样例?: string[]
  不可用目录?: string[]
  已检查目录?: string[]
  检查时间?: string
}

export type LegacyContractStatus = {
  ok: boolean
  data?: { freshness?: Freshness; pending?: LegacyPending }
}

export type SyncState = {
  state: string
  message: string
  total?: number
  started?: string
  finished?: string
}

export type ArchiveSupplier = {
  name: string
  credit_code: string
  contact: string
  tel: string
  email: string
  addr: string
  wechat: string
  legal: string
  bank_name: string
  bank_account: string
  bank_open: string
  last_sign: string
  last_order_amount?: number
  last_order_date?: string
}

export type Archive = { suppliers: ArchiveSupplier[]; party_a: Record<string, unknown> }

export type ExpiryItem = {
  供应商: string
  起始日?: string | null
  到期日?: string | null
  剩余天数?: number | null
  档位?: string
  档位名?: string
  合同号?: string
  合同文件?: string
  来源?: string
  备注?: string
  待确认?: boolean
  最近签约?: string
  合同份数?: number
}

export type ExpiryData = {
  today: string
  total: number
  counts: Record<string, number>
  items: ExpiryItem[]
}

export type OkResp<T> = { ok: true; data: T } | { ok: false; error?: string }

export type DocResp = {
  ok: boolean
  name?: string
  path?: string
  url?: string
  todo?: string[]
  error?: string
}

export type TermResp = {
  ok: boolean
  data?: { 供应商: string; 起始日?: string; 到期日?: string }
  overview?: ExpiryData
  error?: string
}

async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: 'no-store' })
  if (!r.ok) throw new Error(`请求失败：${r.status} ${url}`)
  return (await r.json()) as T
}

export async function postJson<T>(url: string, payload: unknown): Promise<T> {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload ?? {}),
  })
  const text = await r.text()
  try {
    return JSON.parse(text) as T
  } catch {
    // 静态预览服务（python -m http.server）不支持 POST，会返回 HTML
    return {
      ok: false,
      error: '当前页面是“网页预览”模式，只能浏览网页，不能生成合同。请用系统自带的启动方式重新打开。',
    } as T
  }
}

export const fetchSuppliers = (limit = 200, offset = 0) =>
  getJson<SupplierList>(`/api/suppliers?limit=${limit}&offset=${offset}`)

export const updateSupplier = (payload: SupplierUpdateRequest) =>
  requestJson<SupplierUpdateResult>('/api/suppliers', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

export const fetchProductsPage = (params: {
  q?: string
  supplier?: string
  category?: string
  limit?: number
  offset?: number
}) => {
  const qs = new URLSearchParams()
  if (params.q) qs.set('q', params.q)
  if (params.supplier) qs.set('supplier', params.supplier)
  if (params.category) qs.set('category', params.category)
  qs.set('limit', String(params.limit ?? 50))
  qs.set('offset', String(params.offset ?? 0))
  return requestJson<ProductList>(`/api/products?${qs.toString()}`)
}

export const fetchProductFacets = () => requestJson<ProductFacets>('/api/products/facets')

export const matchProduct = (name: string, spec: string) =>
  requestJson<Product | null>(
    `/api/products/match?name=${encodeURIComponent(name)}&spec=${encodeURIComponent(spec)}`,
  )

export const updateProduct = (code: string, payload: ProductUpdateRequest) =>
  requestJson<ProductUpdateResult>(`/api/products/${encodeURIComponent(code)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

export const fetchContracts = (params: {
  q?: string
  supplier?: string
  supplier_exact?: boolean
  limit?: number
  offset?: number
}) => {
  const qs = new URLSearchParams()
  if (params.q) qs.set('q', params.q)
  if (params.supplier) qs.set('supplier', params.supplier)
  if (params.supplier_exact) qs.set('supplier_exact', 'true')
  qs.set('limit', String(params.limit ?? 50))
  qs.set('offset', String(params.offset ?? 0))
  return requestJson<ContractList>(`/api/contracts?${qs.toString()}`)
}

export const fetchSystemInfo = () => getJson<SystemInfo>('/api/system/info')

export const searchProducts = (q: string, supplier: string, limit = 20) =>
  getJson<ProductList>(`/api/products?q=${encodeURIComponent(q)}&preferred_supplier=${encodeURIComponent(supplier)}&limit=${limit}`)

export const fetchContractStatus = () => getJson<LegacyContractStatus>('/api/contract_status')

export const fetchSyncStatus = () => getJson<{ ok: boolean; data?: SyncState }>('/api/sync_status')

export const fetchProductCount = () => getJson<{ total: number }>('/api/products?limit=1')

export const fetchArchive = () => postJson<OkResp<Archive>>('/api/archive', {})

export const fetchExpiry = () => getJson<OkResp<ExpiryData>>('/api/contract_expiry')

export const saveTerm = (p: { 供应商: string; 起始日: string; 到期日: string; 备注: string }) =>
  postJson<TermResp>('/api/save_contract_term', p)

export const deleteTerm = (supplier: string) =>
  postJson<TermResp>('/api/delete_contract_term', { 供应商: supplier })

export const saveSupplier = (partyB: Record<string, string>) =>
  postJson<{ ok: boolean; error?: string }>('/api/save_supplier', partyB)

export const makeContract = (payload: unknown) => postJson<DocResp>('/api/make_contract', payload)

export const makeInfoSheet = (payload: unknown) =>
  postJson<DocResp>('/api/make_info_sheet', payload)

export type ContractSourceErrorItem = {
  index?: number | null
  reason?: string
  message?: string
}

export type ApiResult<T> =
  | { ok: true; data: T }
  | {
      ok: false
      status: number
      code: string
      message: string
      errors: ContractSourceErrorItem[]
    }

async function requestJson<T>(url: string, init?: RequestInit): Promise<ApiResult<T>> {
  let r: Response
  try {
    r = await fetch(url, { cache: 'no-store', ...(init || {}) })
  } catch (e) {
    return {
      ok: false,
      status: 0,
      code: 'network_error',
      message: (e as Error).message || '无法连接服务',
      errors: [],
    }
  }
  const text = await r.text()
  let body: unknown = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = null
  }
  if (r.ok) return { ok: true, data: body as T }
  const obj = (body && typeof body === 'object' ? body : {}) as {
    code?: string
    message?: string
    detail?: { errors?: ContractSourceErrorItem[] } | unknown
  }
  const errors =
    obj.detail && typeof obj.detail === 'object' && Array.isArray((obj.detail as { errors?: unknown }).errors)
      ? ((obj.detail as { errors: ContractSourceErrorItem[] }).errors || [])
      : []
  return {
    ok: false,
    status: r.status,
    code: obj.code || 'http_error',
    message: obj.message || `请求失败：${r.status}`,
    errors,
  }
}

export const fetchContractSources = () =>
  requestJson<ContractSourcesState>('/api/settings/contract-sources')

export const saveContractSources = (sources: string[]) =>
  requestJson<ContractSourcesState>('/api/settings/contract-sources', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sources } satisfies ContractSourcesUpdate),
  })

export const pickContractDirectory = (initialPath?: string) =>
  requestJson<PickedDirectory>('/api/settings/contract-sources/pick-directory', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ initial_path: initialPath || null }),
  })

// ---------------- 合同下载（易快报） ----------------
export type DownloadScope = 'all' | 'active' | 'done' | 'paid'

export type DownloadSettings = {
  out_dir: string
  template: string
  keyword: string
  scope: DownloadScope
  since: string
  delay: number
  limit: number
  codes: string
  refresh: boolean
  dry_run: boolean
  remember_url: boolean
  has_saved_url: boolean
  saved_url_masked: string
}

export type DownloadStartPayload = {
  url?: string | null
  remember_url?: boolean | null
  out_dir?: string | null
  template?: string | null
  keyword?: string | null
  scope?: DownloadScope | null
  since?: string | null
  delay?: number | null
  limit?: number | null
  codes?: string | null
  refresh?: boolean | null
  dry_run?: boolean | null
}

export type DownloadFailedItem = {
  code: string
  file_name: string
  error: string
}

export type DownloadResult = {
  dry_run: boolean
  downloaded: number
  skipped_existing: number
  failed: number
  failed_items: DownloadFailedItem[]
  failed_codes: string[]
  no_attachment: number
  keyword_skipped: number
  targets: number
  stopped: boolean
}

export type DownloadStatus = {
  state: 'idle' | 'running' | 'done' | 'error' | 'stopped' | string
  stage: string
  stage_label: string
  percent: number
  indeterminate: boolean
  detail_done: number
  detail_total: number
  file_done: number
  file_total: number
  downloaded: number
  skipped_existing: number
  failed: number
  no_attachment: number
  keyword_skipped: number
  eta_seconds: number | null
  logs: string[]
  result: DownloadResult | null
  import_state: string
  import_message: string
  error: string
  out_dir: string
  started_at: string
  finished_at: string
  message: string
}

export const fetchDownloadSettings = () =>
  requestJson<DownloadSettings>('/api/download/settings')

export const fetchDownloadStatus = () =>
  requestJson<DownloadStatus>('/api/download/status')

export const startDownload = (payload: DownloadStartPayload) =>
  requestJson<DownloadStatus>('/api/download/start', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

export const stopDownload = () =>
  requestJson<DownloadStatus>('/api/download/stop', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  })
