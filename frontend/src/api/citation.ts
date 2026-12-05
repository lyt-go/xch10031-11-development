/** 案例引用审批接口封装：业务拒绝（含 403/409）也把 JSON 体交回视图层展示。 */
import { request } from './client'
import type {
  CitationResult,
  ClaimRecord,
  CitationCase,
  CitationFragment,
  CitationLicense,
  MaterialCheck,
  Readiness,
  Receipt,
  ReceiptSummary,
  ScenarioPayload,
  ScopeReview,
} from '@/data/citation-types'

async function send<T>(path: string, init?: RequestInit): Promise<{ status: number; data: T }> {
  const response = await request(path, init)
  let data: unknown = null
  try {
    data = await response.json()
  } catch {
    data = null
  }
  return { status: response.status, data: data as T }
}

async function get<T>(path: string): Promise<T> {
  const { data } = await send<T>(path)
  return data
}

async function post<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const { data } = await send<T>(path, { method: 'POST', body: JSON.stringify(body) })
  return data
}

export const citationApi = {
  scenario: () => get<ScenarioPayload>('/api/citation/scenario'),
  reset: () => post<ScenarioPayload>('/api/citation/reset', { confirm: true }),

  listCases: () => get<{ ok: boolean; items: CitationCase[]; total: number }>('/api/citation/cases'),
  fragments: (caseId: string, actor?: string, includeWithdrawn = false) => {
    const q = new URLSearchParams()
    if (actor) q.set('actor', actor)
    if (includeWithdrawn) q.set('include_withdrawn', 'true')
    const suffix = q.toString() ? `?${q}` : ''
    return get<{
      ok: boolean
      case: CitationCase
      license: { id: string; version: number; issued_by: string; issued_at: string; scope_summary: string }
      fragments: CitationFragment[]
      rule: string
    }>(`/api/citation/cases/${encodeURIComponent(caseId)}/fragments${suffix}`)
  },

  listClaims: () => get<{ ok: boolean; items: ClaimRecord[]; total: number }>('/api/citation/claims'),
  createClaim: (body: {
    editor: string
    case_id: string
    campaign_id?: number | null
    fragment_ids: string[]
    purpose?: string
  }) => post<CitationResult & { claim?: ClaimRecord }>('/api/citation/claims', body),

  listLicenses: (caseId?: string) =>
    get<{ ok: boolean; items: CitationLicense[]; total: number }>(
      `/api/citation/licenses${caseId ? `?case_id=${encodeURIComponent(caseId)}` : ''}`,
    ),
  narrow: (licenseId: string, body: Record<string, unknown>) =>
    post<CitationResult & { license?: CitationLicense; scope_review?: ScopeReview | null; affected_usage?: unknown[] }>(
      `/api/citation/licenses/${encodeURIComponent(licenseId)}/narrow`, body),
  usage: (fragmentId: string) =>
    get<{ ok: boolean; fragment: CitationFragment; license_id: string; current_version: number; usage: unknown[]; usage_count: number; queued_count: number; approved_count: number }>(
      `/api/citation/fragments/${encodeURIComponent(fragmentId)}/usage`),
  listScopeReviews: () => get<{ ok: boolean; items: ScopeReview[]; total: number }>('/api/citation/scope-reviews'),
  createScopeReview: (body: Record<string, unknown>) =>
    post<CitationResult & { scope_review?: ScopeReview; affected_usage?: unknown[] }>('/api/citation/scope-reviews', body),
  resolveReview: (reviewId: string, actor: string, conclusion: string) =>
    post<CitationResult & { scope_review?: ScopeReview }>(
      `/api/citation/scope-reviews/${encodeURIComponent(reviewId)}/resolve`,
      { actor, conclusion }),

  listReceipts: () => get<{ ok: boolean; items: ReceiptSummary[]; total: number }>('/api/citation/receipts'),
  createReceipt: (body: Record<string, unknown>) =>
    post<CitationResult & { receipt?: Receipt; readiness?: Readiness }>('/api/citation/receipts', body),
  getReceipt: (receiptNo: string) =>
    get<{ ok: boolean; receipt: Receipt; readiness: Readiness; audit_events: unknown[] }>(
      `/api/citation/receipts/${encodeURIComponent(receiptNo)}`),
  reopen: (receiptNo: string, versionNo?: number) =>
    get<{
      ok: boolean
      receipt_no: string
      reopened_version: number
      form: { title: string; campaign_id?: number; editor: string; reviewer: string; case_id: string; items: Record<string, unknown>[] }
      authorized_fragments: CitationFragment[]
      suggested_anonymous_item: Record<string, unknown> | null
      readiness: Readiness
      message: string
    }>(`/api/citation/receipts/${encodeURIComponent(receiptNo)}/reopen${versionNo ? `?version_no=${versionNo}` : ''}`),
  addVersion: (receiptNo: string, body: { editor: string; items: Record<string, unknown>[]; note?: string }) =>
    post<CitationResult & { receipt?: Receipt; readiness?: Readiness }>(
      `/api/citation/receipts/${encodeURIComponent(receiptNo)}/versions`, body),
  readiness: (receiptNo: string, versionNo?: number) =>
    get<{ ok: boolean; readiness: Readiness }>(
      `/api/citation/receipts/${encodeURIComponent(receiptNo)}/readiness${versionNo ? `?version_no=${versionNo}` : ''}`),
  approve: (receiptNo: string, body: { actor: string; version_no?: number; decision: string; comment?: string }) =>
    post<CitationResult & { receipt?: Receipt; gate?: MaterialCheck[]; readiness?: Readiness; approval?: Record<string, unknown>; attempt?: Record<string, unknown>; code?: string }>(
      `/api/citation/receipts/${encodeURIComponent(receiptNo)}/approve`, body),

  archive: (reviewer: string) =>
    get<{ ok: boolean; reviewer: string; total: number; items: Array<{
      receipt_no: string; title: string; editor: string; status: string; created_at: string;
      current_version: number;
      versions: Array<{ version_no: number; submitted_at: string; submitted_by: string; status: string;
        license_version: number; items: Receipt['versions'][number]['items']; approvals: Receipt['versions'][number]['approvals']; attempts: ApprovalAttemptLite[] }>
    }> }>(`/api/citation/reviewer-archive/${encodeURIComponent(reviewer)}`),
}

type ApprovalAttemptLite = NonNullable<Receipt['versions'][number]['attempts']>[number]
