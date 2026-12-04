import { fetchJson, request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ---- cross-module APIs ----
export function fetchTrenchGrid(siteCode = '') {
  return fetchJson<{ ok: boolean; grid: any[]; count: number }>(
    `/api/trench-grid?site_code=${encodeURIComponent(siteCode)}`,
  )
}

export function fetchStratumProfile(trenchCode = '') {
  return fetchJson<{ ok: boolean; profile: any[]; count: number }>(
    `/api/stratum-profile?trench_code=${encodeURIComponent(trenchCode)}`,
  )
}

export function fetchRestorationProgress() {
  return fetchJson<{ ok: boolean; total: number; completed: number; in_progress: number; pending: number; redo: number; completion_rate: number; env_issues: number; items: any[] }>(
    '/api/restoration-progress',
  )
}

// ---- 未定位续查 / 当日归档 ----

export type ArchiveEligibility = {
  ok: boolean
  eligible: boolean
  message: string
  archive_note: string
  日志编号?: string
  发掘日期?: string
  所属探方?: string
  关联续查单?: string
  保护工作可照常办理: boolean
  unconfirmed_strata: { 暂号遗迹: string; 所属探方: string; 壁面: string; 未确认项: string }[]
  材料补齐责任人: string[]
  handover_no?: string
  保护对象?: string
}

export async function fetchArchiveEligibility(journalId: number): Promise<ArchiveEligibility> {
  return fetchJson<ArchiveEligibility>(`/api/journal-archive-eligibility/${journalId}`)
}

export async function applyJournalArchive(
  journalId: number,
): Promise<{ ok: boolean; message: string; entry?: EntryRow } & Partial<ArchiveEligibility>> {
  const response = await request(`/api/journal-archive/${journalId}`, { method: 'POST' })
  return await response.json()
}

export async function supplementStratum(
  ticketId: number,
  payload: { opening_stratum: string; report_code?: string; operator?: string },
): Promise<{ ok: boolean; message: string; entry?: EntryRow }> {
  const response = await request(`/api/followup-check/${ticketId}/supplement`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new Error(detail.detail ?? '补层失败')
  }
  return await response.json()
}

export async function fetchFollowupTrace(ticketId: number): Promise<Record<string, any>> {
  return fetchJson<Record<string, any>>(`/api/followup-check/${ticketId}/trace`)
}
