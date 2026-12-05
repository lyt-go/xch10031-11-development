/** 案例引用审批领域类型（与后端 /api/citation 契约对应，字段保持宽松以容纳快照）。 */

export type FragmentKind = 'locatable_location' | 'party_identity' | 'anonymous_conclusion' | string

export interface CitationFragment {
  fragment_id: string
  kind: FragmentKind
  title: string
  text: string
  anonymized: boolean
  identifying: boolean
  privacy_tokens?: string[]
  status?: 'authorized' | 'withdrawn' | string
  authorized_at?: string
  withdraw_reason?: string
  withdrawn_at?: string
  withdrawn_by?: string
  decision_note?: string
}

export interface Entrustment {
  id: string
  case_id: string
  reviewer_name: string
  role: string
  granted_by: string
  granted_at: string
  scope: string
  reason: string
}

export interface CitationCase {
  id: string
  violate_record_id: number
  violate_ref: string
  title: string
  case_category: string
  violation_behavior: string
  location_text: string
  party_text: string
  handler_name: string
  handler_title: string
  reconsideration_status: string
  reconsider_info_pending: boolean
  privacy_rule: string
  forbidden_privacy_tokens: string[]
  entrustments: Entrustment[]
  created_at: string
  current_license_version?: number
  license_id?: string
  fragment_counts?: { authorized: number; withdrawn: number; total: number }
}

export interface LicenseVersion {
  version: number
  issued_at: string
  issued_by: string
  issued_by_identity?: string
  change?: string
  note?: string
  scope_summary?: string
  fragments: CitationFragment[]
}

export interface CitationLicense {
  id: string
  case_id: string
  title?: string
  issued_by: string
  issued_by_role?: string
  current_version: number
  updated_at: string
  versions: LicenseVersion[]
}

export interface GateFinding {
  code: string
  severity?: string
  fragment_id?: string
  kind?: string
  token?: string
  message: string
}

export interface MaterialCheck {
  item_key: string
  content_type: string
  title: string
  fragment_refs: string[]
  fragment_details?: { fragment_id: string; kind: string; title: string; status: string; anonymized: boolean }[]
  publishable: boolean
  findings: GateFinding[]
}

export interface SignoffRequirement {
  role: string
  name: string
  action: string
  target_version: number
  needed: boolean
  reason: string
}

export interface Readiness {
  receipt_no: string
  version_no: number
  version_status: string
  receipt_status: string
  license_id: string
  locked_license_version: number
  current_license_version: number
  materials: MaterialCheck[]
  publishable_count: number
  blocked_count: number
  can_approve: boolean
  signoff_requirements: SignoffRequirement[]
  open_scope_reviews: { id: string; status: string; to_version: number | null; requested_by: string; reason: string }[]
  guidance: string
}

export interface DraftItem {
  item_key?: string
  content_type: string
  title?: string
  text: string
  image_desc?: string
  image_placeholder?: string
  fragment_id?: string
  fragment_refs: string[]
  citation_text?: string
  note?: string
}

export interface ApprovalRecord {
  id: string
  at: string
  actor: string
  decision: string
  version_no: number
  comment?: string
  approved_scope?: {
    license_id: string
    license_version: number
    locked_license_version?: number
    item_keys: string[]
    fragment_ids: string[]
    scope_summary: string
    published: boolean
  }
}

export interface ApprovalAttempt {
  id: string
  at: string
  actor: string
  version_no: number
  decision: string
  comment?: string
  basis?: { locked_version: number; locked_license_version: number; current_license_version: number; content_basis: string }
  gate?: MaterialCheck[]
  result?: string
  blocked_item_keys?: string[]
}

export interface ReceiptVersion {
  version_no: number
  submitted_at: string
  submitted_by: string
  status: string
  note?: string
  license_version: number
  items: DraftItem[]
  submit_authorization?: Record<string, unknown>
  approvals: ApprovalRecord[]
  attempts: ApprovalAttempt[]
}

export interface Receipt {
  receipt_no: string
  campaign_id?: number
  campaign_title?: string | null
  title: string
  editor: string
  reviewer: string
  case_id: string
  license_id: string
  claim_id?: string | null
  created_at: string
  current_version: number
  status: string
  published?: boolean
  versions: ReceiptVersion[]
  events?: { at: string; actor: string; action: string; target: string; detail: string }[]
}

export interface ReceiptSummary {
  receipt_no: string
  title: string
  campaign_id?: number
  campaign_title?: string | null
  editor: string
  reviewer: string
  case_id: string
  license_id: string
  claim_id?: string | null
  created_at: string
  current_version: number
  status: string
  published: boolean
  latest_version_status: string
  item_count: number
}

export interface ScopeReview {
  id: string
  case_id: string
  license_id: string
  from_version: number | null
  to_version: number | null
  requested_by: string
  requested_by_identity?: string
  requested_at: string
  reason: string
  status: string
  scope_changes: { fragment_id: string; kind?: string; title?: string; from: string; to: string }[]
  withdrawn_fragment_ids: string[]
  retained_fragment_ids: string[]
  affected_count: number
  affected_receipts: { receipt_no: string; version_no: number; item_key: string; version_status: string; reviewer: string }[]
  resolution?: { conclusion: string; resolved_by: string; resolved_by_identity?: string; resolved_at: string } | null
}

export interface ClaimRecord {
  id: string
  case_id: string
  license_id: string
  license_version: number
  editor: string
  campaign_id?: number
  claimed_at: string
  purpose: string
  fragment_ids: string[]
  fragments: CitationFragment[]
  receipt_no?: string | null
  status: string
}

export interface ScenarioPayload {
  ok: boolean
  schema: string
  cast: Record<string, { name: string; role: string }>
  canonical: Record<string, string>
  case: CitationCase
  license: CitationLicense
  receipts: ReceiptSummary[]
  scope_reviews: ScopeReview[]
  walkthrough: { step: number; action: string; hint: string }[]
}

export interface CitationResult<T = unknown> {
  ok: boolean
  message?: string
  code?: string
  [key: string]: unknown
}
