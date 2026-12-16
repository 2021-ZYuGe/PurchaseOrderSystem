// 日期与到期分档工具（与旧页面一致：分档边界、北京时间的“今天”）。

export function todayISO(): string {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function todayCN(): string {
  const d = new Date(Date.now() + 8 * 60 * 60 * 1000)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}`
}

export function cnDate(s: string | null | undefined): string {
  const p = String(s || '').split('-')
  if (p.length !== 3 || !p[0]) return String(s || '')
  return `${p[0]}年${parseInt(p[1], 10)}月${parseInt(p[2], 10)}日`
}

export function daysLeft(iso: string | null | undefined): number | null {
  if (!iso) return null
  const a = new Date(String(iso).slice(0, 10) + 'T00:00:00')
  const b = new Date(todayISO() + 'T00:00:00')
  if (Number.isNaN(a.getTime())) return null
  return Math.round((a.getTime() - b.getTime()) / 86400000)
}

export const BUCKET_META: Record<string, { label: string; color: string; bg: string }> = {
  expired: { label: '已过期', color: '#dc2626', bg: '#fef2f2' },
  d3: { label: '3 天内', color: '#dc2626', bg: '#fef2f2' },
  d7: { label: '1 周内', color: '#d97706', bg: '#fffbeb' },
  d30: { label: '1 个月内', color: '#d97706', bg: '#fffbeb' },
  d90: { label: '3 个月内', color: '#2563eb', bg: '#eff6ff' },
  d180: { label: '6 个月内', color: '#16a34a', bg: '#f0fdf4' },
  ok: { label: '6 个月以上', color: '#16a34a', bg: '#f0fdf4' },
  pending: { label: '待确认', color: '#d97706', bg: '#fffbeb' },
  unknown: { label: '未登记', color: '#64748b', bg: '#f1f5f9' },
}

export function bucketOf(days: number | null): string {
  if (days === null || days === undefined) return 'unknown'
  if (days < 0) return 'expired'
  if (days <= 3) return 'd3'
  if (days <= 7) return 'd7'
  if (days <= 30) return 'd30'
  if (days <= 90) return 'd90'
  if (days <= 180) return 'd180'
  return 'ok'
}
