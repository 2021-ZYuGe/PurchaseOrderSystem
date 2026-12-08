// 后端 JSON 客户端 + 生成的契约类型。
import type { components } from '../types/api'

export type Supplier = components['schemas']['Supplier']
export type Product = components['schemas']['Product']
export type SupplierList = components['schemas']['SupplierList']
export type ProductList = components['schemas']['ProductList']

export type Freshness = components['schemas']['Freshness']
export type SyncPending = components['schemas']['SyncPending']
export type LegacyContractStatus = {
  ok: boolean
  data?: { freshness?: Freshness; pending?: SyncPending }
}

async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: 'no-store' })
  if (!r.ok) throw new Error(`请求失败：${r.status} ${url}`)
  return (await r.json()) as T
}

export const fetchSuppliers = (limit = 200) =>
  getJson<SupplierList>(`/api/suppliers?limit=${limit}`)

export const searchProducts = (q: string, limit = 20) =>
  getJson<ProductList>(`/api/products?q=${encodeURIComponent(q)}&limit=${limit}`)

export const fetchContractStatus = () => getJson<LegacyContractStatus>('/api/contract_status')
