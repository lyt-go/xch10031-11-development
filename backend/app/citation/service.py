"""案例引用审批领域服务：受控领用、许可版本与授权核验、送审锁定、
批准闸门、许可缩小与范围复核、片段使用核对、原审核员回查。

业务规则集中在本文件，路由层只做参数收发；状态由 CitationStore 原子落盘。
"""
from __future__ import annotations

from typing import Any

from app.citation.schemas import (
    ApprovePayload,
    ClaimPayload,
    NewVersionPayload,
    NarrowPayload,
    ResolveReviewPayload,
    ScopeReviewPayload,
    SubmitDraftPayload,
)
from app.citation.seed_scenario import (
    CASE_ID,
    ENTRUSTED_REVIEWER_NAME,
    HANDLER_NAME,
    LICENSE_ID,
    REVIEWER_NAME,
)
from app.citation.store import CitationStore, citation_store, now_str, today_compact
from app.store import store as main_store


class CitationError(Exception):
    """可预期的业务/权限错误；路由统一转成 {ok:false,...} 响应。"""

    def __init__(self, message: str, *, code: str = "CITATION_ERROR", status: int = 200,
                 extra: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status
        self.extra = extra or {}


# ---------------------------------------------------------------------------
# 纯查询/规则函数
# ---------------------------------------------------------------------------

def _find_case(state: dict[str, Any], case_id: str | None) -> dict[str, Any]:
    cid = case_id or CASE_ID
    case = next((c for c in state["cases"] if c["id"] == cid), None)
    if case is None:
        raise CitationError(f"违规档案案例不存在：{cid}", code="CASE_NOT_FOUND", status=404)
    return case


def _find_license(state: dict[str, Any], license_id: str | None) -> dict[str, Any]:
    lid = license_id or LICENSE_ID
    doc = next((l for l in state["licenses"] if l["id"] == lid), None)
    if doc is None:
        raise CitationError(f"可引用许可不存在：{lid}", code="LICENSE_NOT_FOUND", status=404)
    return doc


def _latest_version(license_doc: dict[str, Any]) -> dict[str, Any]:
    return license_doc["versions"][-1]


def _fragment_map(license_doc: dict[str, Any], version: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    ver = version or _latest_version(license_doc)
    return {f["fragment_id"]: f for f in ver["fragments"]}


def _find_receipt(state: dict[str, Any], receipt_no: str) -> dict[str, Any]:
    receipt = next((r for r in state["receipts"] if r["receipt_no"] == receipt_no), None)
    if receipt is None:
        raise CitationError(f"宣传送审凭条不存在：{receipt_no}", code="RECEIPT_NOT_FOUND", status=404)
    return receipt


def _find_version(receipt: dict[str, Any], version_no: int | None) -> dict[str, Any]:
    vn = version_no if version_no is not None else receipt["current_version"]
    version = next((v for v in receipt["versions"] if v["version_no"] == vn), None)
    if version is None:
        raise CitationError(f"凭条 {receipt['receipt_no']} 没有 v{vn} 审核版本",
                            code="VERSION_NOT_FOUND", status=404)
    return version


def _add_event(state: dict[str, Any], actor: str, action: str, target: str, detail: str) -> dict[str, Any]:
    state["seq"]["event"] += 1
    event = {
        "id": f"EVT-{state['seq']['event']:05d}",
        "at": now_str(),
        "actor": actor,
        "action": action,
        "target": target,
        "detail": detail,
    }
    state["events"].append(event)
    return event


def _normalize_item(raw: dict[str, Any], index: int) -> dict[str, Any]:
    refs = list(raw.get("fragment_refs") or [])
    if not refs and raw.get("fragment_id"):
        refs = [raw["fragment_id"]]
    item = {
        "item_key": raw.get("item_key") or f"ITM-N{index + 1:02d}",
        "content_type": raw.get("content_type") or "text",
        "title": raw.get("title") or "",
        "text": raw.get("text") or "",
        "image_desc": raw.get("image_desc") or "",
        "image_placeholder": raw.get("image_placeholder") or "",
        "fragment_refs": refs,
        "citation_text": raw.get("citation_text") or "",
        "note": raw.get("note") or "",
    }
    return item


def evaluate_items(
    case: dict[str, Any],
    license_doc: dict[str, Any],
    items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """按“锁定稿件内容 + 当前有效许可 + 复议待查隐私规则”逐段核对可发布性。"""
    latest = _latest_version(license_doc)
    frag_map = _fragment_map(license_doc, latest)
    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def add_finding(bucket: list[dict[str, Any]], finding: dict[str, Any]) -> None:
        key = (finding["code"], str(finding.get("fragment_id") or finding.get("token") or finding.get("message")))
        if key not in seen:
            seen.add(key)
            bucket.append(finding)

    for idx, item in enumerate(items):
        findings: list[dict[str, Any]] = []
        ref_summaries: list[dict[str, Any]] = []
        for fid in item.get("fragment_refs", []):
            frag = frag_map.get(fid)
            if frag is None:
                add_finding(findings, {
                    "code": "fragment_not_found", "severity": "block", "fragment_id": fid,
                    "message": f"引用片段 {fid} 不在许可 {license_doc['id']} 当前 v{latest['version']} 中",
                })
                continue
            ref_summaries.append({
                "fragment_id": fid, "kind": frag.get("kind"), "title": frag.get("title"),
                "status": frag.get("status"), "anonymized": bool(frag.get("anonymized")),
            })
            if frag.get("status") != "authorized":
                add_finding(findings, {
                    "code": "license_withdrawn", "severity": "block", "fragment_id": fid,
                    "kind": frag.get("kind"), "fragment_status": frag.get("status"),
                    "withdraw_reason": frag.get("withdraw_reason", ""),
                    "message": (
                        f"片段「{frag.get('title', fid)}」已在许可 v{latest['version']} 中"
                        f"被{frag.get('status', '收回')}：{frag.get('withdraw_reason', '承办更正准用范围')}；"
                        "撤回片段不能随稿发布"
                    ),
                })
            if case.get("reconsider_info_pending") and frag.get("identifying"):
                add_finding(findings, {
                    "code": "privacy_identifying_fragment", "severity": "block", "fragment_id": fid,
                    "kind": frag.get("kind"),
                    "message": "复议信息仍待查：姓名或可单独定位当事人的片段不得进入可发布稿件",
                })
        haystack = " ".join(str(item.get(k, "") or "") for k in
                           ("title", "text", "image_desc", "image_placeholder", "citation_text"))
        for token in case.get("forbidden_privacy_tokens", []):
            if token and token in haystack:
                add_finding(findings, {
                    "code": "privacy_token", "severity": "block", "token": token,
                    "message": f"稿件文字含复议待查敏感信息「{token}」，须删除或匿名化",
                })
        results.append({
            "item_key": item.get("item_key") or f"ITM-{idx + 1:02d}",
            "content_type": item.get("content_type", "text"),
            "title": item.get("title", ""),
            "fragment_refs": list(item.get("fragment_refs", [])),
            "fragment_details": ref_summaries,
            "publishable": not any(f.get("severity") == "block" for f in findings),
            "findings": findings,
        })
    return results


def authorization_check_at_submit(
    license_doc: dict[str, Any], items: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """送审时只核对“引用片段是否为当前许可授权状态”，并固化版本快照。"""
    latest = _latest_version(license_doc)
    frag_map = _fragment_map(license_doc, latest)
    rows = []
    for item in items:
        rows.append({
            "item_key": item["item_key"],
            "fragment_refs": list(item.get("fragment_refs", [])),
            "results": [
                {
                    "fragment_id": fid,
                    "status": (frag_map.get(fid) or {}).get("status", "missing"),
                    "license_version": latest["version"],
                }
                for fid in item.get("fragment_refs", [])
            ],
        })
    return rows


def compute_usage(state: dict[str, Any], fragment_ids: list[str]) -> list[dict[str, Any]]:
    """核对哪些稿件（含历史版本与当时批准范围）还在使用指定片段。"""
    wanted = set(fragment_ids)
    usage: list[dict[str, Any]] = []
    for receipt in state["receipts"]:
        for version in receipt["versions"]:
            for item in version.get("items", []):
                refs = set(item.get("fragment_refs", []))
                hit = refs & wanted
                if not hit:
                    continue
                approval = next(
                    (a for a in version.get("approvals", []) if a.get("decision") == "approved"),
                    None,
                )
                usage.append({
                    "receipt_no": receipt["receipt_no"],
                    "title": receipt["title"],
                    "editor": receipt["editor"],
                    "reviewer": receipt["reviewer"],
                    "campaign_id": receipt.get("campaign_id"),
                    "version_no": version["version_no"],
                    "version_status": version.get("status"),
                    "receipt_status": receipt.get("status"),
                    "published": bool(receipt.get("published")),
                    "submitted_at": version.get("submitted_at"),
                    "item_key": item.get("item_key"),
                    "content_type": item.get("content_type"),
                    "item_title": item.get("title"),
                    "fragment_ids": sorted(hit),
                    "locked_license_version": version.get("license_version"),
                    "approved_by": approval.get("actor") if approval else None,
                    "approved_at": approval.get("at") if approval else None,
                    "approved_scope": approval.get("approved_scope") if approval else None,
                })
    return usage


def authorize_license_action(state: dict[str, Any], case: dict[str, Any], actor: str) -> dict[str, Any]:
    """只有违规档案承办人，或本案获明确委托的复核人，才能授权/更正许可。"""
    name = (actor or "").strip()
    if not name:
        raise CitationError("请填写操作人姓名（承办人或获委托复核人）", code="ACTOR_REQUIRED")
    live_handler = ""
    record = main_store.find("violate_record", case.get("violate_record_id"))
    if record:
        live_handler = str(record.get("执法人员") or "").strip()
    handler = live_handler or case.get("handler_name", HANDLER_NAME)
    if name == handler or name == case.get("handler_name") or name == HANDLER_NAME:
        return {"authorized": True, "identity": "handler", "name": handler}
    entrustment = next(
        (e for e in case.get("entrustments", []) if e.get("reviewer_name") == name), None
    )
    if entrustment:
        return {
            "authorized": True, "identity": "entrusted_reviewer",
            "name": name, "entrustment_id": entrustment["id"],
            "granted_by": entrustment["granted_by"],
        }
    entrusted_names = "、".join(e["reviewer_name"] for e in case.get("entrustments", [])) or "无"
    raise CitationError(
        f"「{name}」不能授权领用或更正本案许可：可授权人仅限违规档案承办人「{handler}」"
        f"或本案获明确委托的复核人（{entrusted_names}）。",
        code="NOT_AUTHORIZED", status=403,
        extra={"allowed_handlers": [handler], "entrusted_reviewers": [
            e["reviewer_name"] for e in case.get("entrustments", [])]},
    )


def build_readiness(state: dict[str, Any], receipt: dict[str, Any], version_no: int | None = None) -> dict[str, Any]:
    version = _find_version(receipt, version_no)
    case = _find_case(state, receipt["case_id"])
    license_doc = _find_license(state, receipt["license_id"])
    materials = evaluate_items(case, license_doc, version.get("items", []))
    blocked = [m for m in materials if not m["publishable"]]
    current_v = _latest_version(license_doc)["version"]
    signoffs: list[dict[str, Any]] = []
    if version.get("status") != "已批准":
        signoffs.append({
            "role": "稿件审核员",
            "name": receipt["reviewer"],
            "action": "批准签认",
            "target_version": version["version_no"],
            "needed": True,
            "reason": (
                f"送审版本 v{version['version_no']} 尚未经原审核员「{receipt['reviewer']}」签认；"
                + ("当前仍有不可发布材料，需先按凭条换版后再批准。" if blocked
                   else "按当前许可与隐私规则核对，材料均可发布，等待批准。")
            ),
        })
    for approval in version.get("approvals", []):
        scope = approval.get("approved_scope") or {}
        locked_v = scope.get("license_version")
        if approval.get("decision") == "approved" and isinstance(locked_v, int) and locked_v < current_v:
            signoffs.append({
                "role": "稿件审核员",
                "name": approval.get("actor") or receipt["reviewer"],
                "action": "范围变更后重新查验签认",
                "target_version": version["version_no"],
                "needed": True,
                "reason": (
                    f"该版本曾按许可 v{locked_v} 取得批准范围，许可现已更正至 v{current_v}，"
                    "原批准范围涉及被收回片段，需原审核员按新版重新查验。"
                ),
            })
    open_reviews = [
        {"id": r["id"], "status": r["status"], "to_version": r["to_version"],
         "requested_by": r["requested_by"], "reason": r["reason"]}
        for r in state["scope_reviews"]
        if r["case_id"] == case["id"] and r["status"] == "复核中"
    ]
    return {
        "receipt_no": receipt["receipt_no"],
        "version_no": version["version_no"],
        "version_status": version.get("status"),
        "receipt_status": receipt.get("status"),
        "license_id": license_doc["id"],
        "locked_license_version": version.get("license_version"),
        "current_license_version": current_v,
        "materials": materials,
        "publishable_count": sum(1 for m in materials if m["publishable"]),
        "blocked_count": len(blocked),
        "can_approve": not blocked and version.get("status") != "已批准",
        "signoff_requirements": signoffs,
        "open_scope_reviews": open_reviews,
        "guidance": (
            "存在被收回或复议待查材料：请从宣传送审凭条重新打开表单，"
            "仅递交匿名结论段，再由原审核员重新签认。"
            if blocked else
            "全部材料按当前许可可发布；由指定原审核员办理批准即可。"
        ),
    }


# ---------------------------------------------------------------------------
# 服务
# ---------------------------------------------------------------------------

class CitationService:
    def __init__(self, store: CitationStore = citation_store) -> None:
        self.store = store

    # -- 场景发现与重置 -----------------------------------------------------

    def scenario(self) -> dict[str, Any]:
        state = self.store.load()
        return self._scenario_payload(state)

    @staticmethod
    def _scenario_payload(state: dict[str, Any]) -> dict[str, Any]:
        case = state["cases"][0]
        license_doc = state["licenses"][0]
        return {
            "ok": True,
            "schema": state["schema"],
            "cast": state["people"],
            "canonical": {
                "case_id": CASE_ID,
                "license_id": LICENSE_ID,
                "old_receipt": "SX-20261205-001",
                "history_receipt": "SX-20261201-007",
                "editor": "林晓宣",
                "handler": HANDLER_NAME,
                "reviewer": REVIEWER_NAME,
                "entrusted_reviewer": ENTRUSTED_REVIEWER_NAME,
            },
            "case": case,
            "license": {
                "id": license_doc["id"],
                "case_id": license_doc["case_id"],
                "current_version": license_doc["current_version"],
                "issued_by": license_doc["issued_by"],
                "updated_at": license_doc["updated_at"],
                "versions": license_doc["versions"],
            },
            "receipts": [CitationService._receipt_summary(r) for r in state["receipts"]],
            "scope_reviews": state["scope_reviews"],
            "walkthrough": [
                {"step": 1, "action": "editor_claim_and_submit",
                 "hint": "编辑在受控入口领用授权片段并提交送审（种子凭条 SX-20261205-001 v1 已锁定）"},
                {"step": 2, "action": "handler_narrow_scope",
                 "hint": "承办人提交缩小准用范围请求：收回 FRAG-LOC-01/FRAG-NAME-01，保留 FRAG-CONC-01"},
                {"step": 3, "action": "reviewer_attempt_approve_v1",
                 "hint": "原审核员沈国审先尝试批准旧稿 v1 的已有图文，闸门应拦截撤回片段"},
                {"step": 4, "action": "reopen_from_receipt",
                 "hint": "从凭条 SX-20261205-001 重新打开表单"},
                {"step": 5, "action": "submit_anonymous_version",
                 "hint": "递交只含匿名结论 FRAG-CONC-01 的新版本 v2"},
                {"step": 6, "action": "check_readiness_and_resign",
                 "hint": "核对仍可发布材料与需要重新签认的人（沈国审）"},
                {"step": 7, "action": "reviewer_approve_v2_and_archive",
                 "hint": "原审核员批准 v2，并在回查档案中查验历次送审与批准范围"},
            ],
        }

    def reset(self) -> dict[str, Any]:
        state = self.store.reset()
        return self._scenario_payload(state)

    # -- 案例与受控片段入口 -------------------------------------------------

    def list_cases(self) -> dict[str, Any]:
        state = self.store.load()
        items = []
        for case in state["cases"]:
            license_doc = _find_license(state, next(
                (l["id"] for l in state["licenses"] if l["case_id"] == case["id"]), LICENSE_ID))
            latest = _latest_version(license_doc)
            items.append({
                **case,
                "current_license_version": license_doc["current_version"],
                "license_id": license_doc["id"],
                "fragment_counts": {
                    "authorized": sum(1 for f in latest["fragments"] if f["status"] == "authorized"),
                    "withdrawn": sum(1 for f in latest["fragments"] if f["status"] == "withdrawn"),
                    "total": len(latest["fragments"]),
                },
            })
        return {"ok": True, "items": items, "total": len(items)}

    def get_case(self, case_id: str) -> dict[str, Any]:
        state = self.store.load()
        case = _find_case(state, case_id)
        licenses = [l for l in state["licenses"] if l["case_id"] == case["id"]]
        return {"ok": True, "case": case, "licenses": licenses,
                "claims": [c for c in state["claims"] if c["case_id"] == case["id"]]}

    def available_fragments(self, case_id: str | None, actor: str | None,
                            include_withdrawn: bool = False) -> dict[str, Any]:
        """受控入口：宣传人员只能拿到当前许可中仍为 authorized 的案例片段。"""
        state = self.store.load()
        case = _find_case(state, case_id)
        license_doc = _find_license(state, next(
            (l["id"] for l in state["licenses"] if l["case_id"] == case["id"]), None))
        latest = _latest_version(license_doc)
        fragments = latest["fragments"]
        if not include_withdrawn:
            fragments = [f for f in fragments if f["status"] == "authorized"]
        return {
            "ok": True,
            "entry": "violation-case-citation",
            "actor": actor or None,
            "case": {"id": case["id"], "title": case["title"], "handler_name": case["handler_name"],
                     "reconsider_status": case["reconsider_status"],
                     "reconsider_info_pending": case["reconsider_info_pending"]},
            "license": {"id": license_doc["id"], "version": latest["version"],
                        "issued_by": latest["issued_by"], "issued_at": latest["issued_at"],
                        "scope_summary": latest.get("scope_summary", "")},
            "fragments": fragments,
            "rule": "仅展示承办人/获委托复核人在当前许可中授权公开的片段；撤回片段不在领用入口出现。",
        }

    # -- 领用 ---------------------------------------------------------------

    def list_claims(self) -> dict[str, Any]:
        state = self.store.load()
        return {"ok": True, "items": list(reversed(state["claims"])), "total": len(state["claims"])}

    def create_claim(self, payload: ClaimPayload) -> dict[str, Any]:
        editor = (payload.editor or "").strip()
        if not editor:
            raise CitationError("请填写领用编辑姓名", code="EDITOR_REQUIRED")
        with self.store.mutate() as state:
            case = _find_case(state, payload.case_id)
            license_doc = _find_license(state, next(
                (l["id"] for l in state["licenses"] if l["case_id"] == case["id"]), None))
            latest = _latest_version(license_doc)
            wanted = list(payload.fragment_ids)
            if not wanted:
                raise CitationError("请至少选择一个授权片段", code="FRAGMENTS_REQUIRED")
            picked = []
            for fid in wanted:
                frag = _fragment_map(license_doc, latest).get(fid)
                if frag is None:
                    raise CitationError(f"片段 {fid} 不存在于当前许可", code="FRAGMENT_NOT_FOUND")
                if frag["status"] != "authorized":
                    raise CitationError(
                        f"片段「{frag.get('title', fid)}」已收回，不能从受控入口领用",
                        code="FRAGMENT_WITHDRAWN")
                picked.append(frag)
            state["seq"]["claim"] += 1
            claim_id = f"CLAIM-{today_compact()}-{state['seq']['claim']:03d}"
            claim = {
                "id": claim_id,
                "case_id": case["id"],
                "license_id": license_doc["id"],
                "license_version": latest["version"],
                "editor": editor,
                "campaign_id": payload.campaign_id,
                "claimed_at": now_str(),
                "purpose": payload.purpose or "",
                "fragment_ids": [f["fragment_id"] for f in picked],
                "fragments": [
                    {"fragment_id": f["fragment_id"], "kind": f["kind"], "title": f["title"],
                     "text": f["text"], "anonymized": f["anonymized"], "identifying": f["identifying"]}
                    for f in picked
                ],
                "receipt_no": None,
                "status": "已领用",
            }
            state["claims"].append(claim)
            _add_event(state, editor, "claim", claim_id,
                       f"从受控入口领用 {len(picked)} 个授权片段（许可 {license_doc['id']} v{latest['version']}）")
        return {"ok": True, "message": f"领用成功：已取得 {len(picked)} 个授权案例片段，领用凭证 {claim_id}",
                "claim": claim}

    # -- 许可与范围复核 -----------------------------------------------------

    def list_licenses(self, case_id: str | None = None) -> dict[str, Any]:
        state = self.store.load()
        docs = state["licenses"]
        if case_id:
            docs = [l for l in docs if l["case_id"] == case_id]
        return {"ok": True, "items": docs, "total": len(docs)}

    def get_license(self, license_id: str) -> dict[str, Any]:
        state = self.store.load()
        return {"ok": True, "license": _find_license(state, license_id)}

    def fragment_usage(self, fragment_id: str) -> dict[str, Any]:
        state = self.store.load()
        license_doc = next((l for l in state["licenses"]
                            if any(f["fragment_id"] == fragment_id
                                   for v in l["versions"] for f in v["fragments"])), None)
        if license_doc is None:
            raise CitationError(f"未找到片段 {fragment_id} 所属许可", code="FRAGMENT_NOT_FOUND", status=404)
        latest = _latest_version(license_doc)
        frag = _fragment_map(license_doc, latest).get(fragment_id)
        usage = compute_usage(state, [fragment_id])
        return {
            "ok": True,
            "fragment": frag,
            "license_id": license_doc["id"],
            "current_version": latest["version"],
            "usage": usage,
            "usage_count": len(usage),
            "queued_count": sum(1 for u in usage if u["version_status"] == "送审排队"),
            "approved_count": sum(1 for u in usage if u["version_status"] == "已批准"),
        }

    def list_scope_reviews(self) -> dict[str, Any]:
        state = self.store.load()
        return {"ok": True, "items": list(reversed(state["scope_reviews"])),
                "total": len(state["scope_reviews"])}

    def narrow_license(self, license_id: str, payload: NarrowPayload) -> dict[str, Any]:
        reason = (payload.reason or "").strip()
        if not reason:
            raise CitationError("提交缩小准用范围请求必须说明更正原因（如复议信息仍待查）",
                                code="REASON_REQUIRED")
        with self.store.mutate() as state:
            license_doc = _find_license(state, license_id)
            case = _find_case(state, license_doc["case_id"])
            auth = authorize_license_action(state, case, payload.actor)

            decisions: dict[str, str] = {}
            for fid in payload.withdraw_fragment_ids:
                decisions[fid] = "withdrawn"
            for fid in payload.retain_fragment_ids:
                decisions[fid] = "authorized"
            for row in payload.scope:
                fid = str(row.get("fragment_id") or "")
                decision = str(row.get("decision") or "")
                if fid and decision in ("authorized", "withdrawn"):
                    decisions[fid] = decision
            if not decisions:
                raise CitationError(
                    "请明确缩小后的片段准用范围（withdraw_fragment_ids / retain_fragment_ids）",
                    code="SCOPE_EMPTY")

            prev_version = _latest_version(license_doc)
            prev_map = _fragment_map(license_doc, prev_version)
            for fid in decisions:
                if fid not in prev_map:
                    raise CitationError(f"片段 {fid} 不属于许可 {license_id}", code="FRAGMENT_NOT_FOUND")

            new_version_no = license_doc["current_version"] + 1
            new_fragments: list[dict[str, Any]] = []
            changes: list[dict[str, Any]] = []
            for frag in prev_version["fragments"]:
                updated = dict(frag)
                decision = decisions.get(frag["fragment_id"])
                if decision == "withdrawn" and frag.get("status") == "authorized":
                    updated["status"] = "withdrawn"
                    updated["withdrawn_at"] = now_str()
                    updated["withdrawn_by"] = payload.actor.strip()
                    updated["withdraw_reason"] = reason
                    changes.append({"fragment_id": frag["fragment_id"], "kind": frag.get("kind"),
                                    "title": frag.get("title"), "from": "authorized", "to": "withdrawn"})
                elif decision == "authorized":
                    updated["status"] = "authorized"
                    updated["reconfirmed_at"] = now_str()
                    updated["reconfirmed_by"] = payload.actor.strip()
                    if reason:
                        updated["decision_note"] = reason
                    if frag.get("status") != "authorized":
                        changes.append({"fragment_id": frag["fragment_id"], "kind": frag.get("kind"),
                                        "title": frag.get("title"), "from": frag.get("status"), "to": "authorized"})
                new_fragments.append(updated)

            if not changes:
                raise CitationError("许可范围与当前版本一致，没有可生效的缩小/更正内容",
                                    code="SCOPE_NO_CHANGE")

            withdrawn_ids = [c["fragment_id"] for c in changes if c["to"] == "withdrawn"]
            retained_ids = [f["fragment_id"] for f in new_fragments if f["status"] == "authorized"]
            scope_summary = (
                "更正后准用范围：收回 " + "、".join(withdrawn_ids) +
                ("；保留 " + "、".join(retained_ids) if retained_ids else "；无保留片段")
            )
            version_doc = {
                "version": new_version_no,
                "issued_at": now_str(),
                "issued_by": payload.actor.strip(),
                "issued_by_identity": auth["identity"],
                "change": "narrow_scope",
                "note": reason,
                "scope_summary": scope_summary,
                "fragments": new_fragments,
            }
            license_doc["versions"].append(version_doc)
            license_doc["current_version"] = new_version_no
            license_doc["updated_at"] = version_doc["issued_at"]
            _add_event(state, payload.actor.strip(), "narrow_license", license_id,
                       f"许可更正至 v{new_version_no}：{scope_summary}；原因：{reason}")

            review = None
            affected: list[dict[str, Any]] = []
            if payload.create_scope_review:
                state["seq"]["scope_review"] += 1
                review_id = f"SCOPE-REV-{state['seq']['scope_review']:03d}"
                affected = compute_usage(state, withdrawn_ids)
                review = {
                    "id": review_id,
                    "case_id": case["id"],
                    "license_id": license_id,
                    "from_version": prev_version["version"],
                    "to_version": new_version_no,
                    "requested_by": payload.actor.strip(),
                    "requested_by_identity": auth["identity"],
                    "requested_at": now_str(),
                    "reason": reason,
                    "status": "复核中",
                    "scope_changes": changes,
                    "withdrawn_fragment_ids": withdrawn_ids,
                    "retained_fragment_ids": retained_ids,
                    "affected_count": len(affected),
                    "affected_receipts": [
                        {"receipt_no": u["receipt_no"], "version_no": u["version_no"],
                         "item_key": u["item_key"], "version_status": u["version_status"],
                         "reviewer": u["reviewer"]}
                        for u in affected
                    ],
                    "resolution": None,
                }
                state["scope_reviews"].append(review)
                _add_event(state, payload.actor.strip(), "create_scope_review", review_id,
                           f"发起范围复核，核对到 {len(affected)} 处稿件材料仍在用被收回片段")

        return {
            "ok": True,
            "message": (
                f"许可已更正至 v{new_version_no}：收回 {len(withdrawn_ids)} 个片段、"
                f"保留 {len(retained_ids)} 个授权片段"
                + (f"；范围复核单 {review['id']} 已发起，发现 {len(affected)} 处在用材料" if review else "")
            ),
            "license": license_doc,
            "scope_review": review,
            "affected_usage": affected,
        }

    def create_scope_review(self, payload: ScopeReviewPayload) -> dict[str, Any]:
        reason = (payload.reason or "").strip()
        if not reason:
            raise CitationError("发起范围复核必须填写事由", code="REASON_REQUIRED")
        if payload.narrow or payload.withdraw_fragment_ids:
            narrow = NarrowPayload(
                actor=payload.actor, reason=reason,
                withdraw_fragment_ids=payload.withdraw_fragment_ids or payload.fragment_ids,
                create_scope_review=True,
            )
            return self.narrow_license(LICENSE_ID, narrow)
        with self.store.mutate() as state:
            case = _find_case(state, payload.case_id)
            auth = authorize_license_action(state, case, payload.actor)
            fragment_ids = payload.fragment_ids
            if not fragment_ids:
                license_doc = _find_license(state, next(
                    (l["id"] for l in state["licenses"] if l["case_id"] == case["id"]), LICENSE_ID))
                fragment_ids = [f["fragment_id"] for f in _latest_version(license_doc)["fragments"]]
            affected = compute_usage(state, fragment_ids)
            state["seq"]["scope_review"] += 1
            review_id = f"SCOPE-REV-{state['seq']['scope_review']:03d}"
            review = {
                "id": review_id,
                "case_id": case["id"],
                "license_id": LICENSE_ID,
                "from_version": None, "to_version": None,
                "requested_by": payload.actor.strip(),
                "requested_by_identity": auth["identity"],
                "requested_at": now_str(),
                "reason": reason,
                "status": "复核中",
                "scope_changes": [],
                "withdrawn_fragment_ids": [],
                "retained_fragment_ids": [],
                "fragment_ids": fragment_ids,
                "affected_count": len(affected),
                "affected_receipts": [
                    {"receipt_no": u["receipt_no"], "version_no": u["version_no"],
                     "item_key": u["item_key"], "version_status": u["version_status"],
                     "reviewer": u["reviewer"]}
                    for u in affected
                ],
                "resolution": None,
            }
            state["scope_reviews"].append(review)
            _add_event(state, payload.actor.strip(), "create_scope_review", review_id,
                       f"发起片段使用范围复核，核对到 {len(affected)} 处在用材料")
        return {"ok": True, "message": f"范围复核单 {review_id} 已发起，核对到 {len(affected)} 处在用材料",
                "scope_review": review, "affected_usage": affected}

    def resolve_scope_review(self, review_id: str, payload: ResolveReviewPayload) -> dict[str, Any]:
        conclusion = (payload.conclusion or "").strip()
        if not conclusion:
            raise CitationError("请填写范围复核结论", code="CONCLUSION_REQUIRED")
        with self.store.mutate() as state:
            review = next((r for r in state["scope_reviews"] if r["id"] == review_id), None)
            if review is None:
                raise CitationError(f"范围复核单不存在：{review_id}", code="REVIEW_NOT_FOUND", status=404)
            case = _find_case(state, review["case_id"])
            auth = authorize_license_action(state, case, payload.actor)
            review["status"] = "已复核"
            review["resolution"] = {"conclusion": conclusion, "resolved_by": payload.actor.strip(),
                                    "resolved_by_identity": auth["identity"], "resolved_at": now_str()}
            _add_event(state, payload.actor.strip(), "resolve_scope_review", review_id, conclusion)
        return {"ok": True, "message": f"范围复核单 {review_id} 已办结：{conclusion}",
                "scope_review": review}

    # -- 送审凭条与版本 -----------------------------------------------------

    @staticmethod
    def _receipt_summary(receipt: dict[str, Any]) -> dict[str, Any]:
        latest = receipt["versions"][-1]
        return {
            "receipt_no": receipt["receipt_no"],
            "title": receipt["title"],
            "campaign_id": receipt.get("campaign_id"),
            "campaign_title": receipt.get("campaign_title"),
            "editor": receipt["editor"],
            "reviewer": receipt["reviewer"],
            "case_id": receipt["case_id"],
            "license_id": receipt["license_id"],
            "claim_id": receipt.get("claim_id"),
            "created_at": receipt["created_at"],
            "current_version": receipt["current_version"],
            "status": receipt["status"],
            "published": bool(receipt.get("published")),
            "latest_version_status": latest.get("status"),
            "item_count": len(latest.get("items", [])),
        }

    def list_receipts(self) -> dict[str, Any]:
        state = self.store.load()
        items = sorted(state["receipts"], key=lambda r: r["created_at"], reverse=True)
        return {"ok": True, "items": [self._receipt_summary(r) for r in items],
                "total": len(items)}

    def get_receipt(self, receipt_no: str) -> dict[str, Any]:
        state = self.store.load()
        receipt = _find_receipt(state, receipt_no)
        readiness = build_readiness(state, receipt)
        return {"ok": True, "receipt": receipt, "readiness": readiness,
                "audit_events": [e for e in state["events"]
                                 if e["target"] == receipt_no or e["target"] in
                                 {v["version_no"] and f"v{v['version_no']}" for v in receipt["versions"]}]}

    def reopen_form(self, receipt_no: str, version_no: int | None = None) -> dict[str, Any]:
        state = self.store.load()
        receipt = _find_receipt(state, receipt_no)
        version = _find_version(receipt, version_no)
        case = _find_case(state, receipt["case_id"])
        license_doc = _find_license(state, receipt["license_id"])
        authorized = [f for f in _latest_version(license_doc)["fragments"] if f["status"] == "authorized"]
        anonymous = next((f for f in authorized if f["kind"] == "anonymous_conclusion"), None)
        form_items = [
            {
                "item_key": it.get("item_key"),
                "content_type": it.get("content_type", "text"),
                "title": it.get("title", ""),
                "text": it.get("text", ""),
                "image_desc": it.get("image_desc", ""),
                "fragment_id": (it.get("fragment_refs") or [None])[0],
                "fragment_refs": list(it.get("fragment_refs", [])),
                "citation_text": it.get("citation_text", ""),
                "note": it.get("note", ""),
            }
            for it in version.get("items", [])
        ]
        suggested = None
        if anonymous:
            suggested = {
                "content_type": "text",
                "title": "复议案例匿名结论",
                "text": anonymous["text"],
                "fragment_refs": [anonymous["fragment_id"]],
                "citation_text": anonymous["text"],
            }
        return {
            "ok": True,
            "receipt_no": receipt_no,
            "reopened_version": version["version_no"],
            "form": {
                "title": receipt["title"],
                "campaign_id": receipt.get("campaign_id"),
                "editor": receipt["editor"],
                "reviewer": receipt["reviewer"],
                "case_id": receipt["case_id"],
                "note": "",
                "items": form_items,
            },
            "authorized_fragments": authorized,
            "suggested_anonymous_item": suggested,
            "readiness": build_readiness(state, receipt, version["version_no"]),
            "message": "已从宣传送审凭条重新打开表单；可只保留当前许可仍授权的匿名结论段后递交新版本。",
        }

    def create_receipt(self, payload: SubmitDraftPayload) -> dict[str, Any]:
        editor = (payload.editor or "").strip()
        title = (payload.title or "").strip()
        if not editor:
            raise CitationError("请填写送审编辑姓名", code="EDITOR_REQUIRED")
        if not title:
            raise CitationError("稿件标题不能为空", code="TITLE_REQUIRED")
        if not payload.items:
            raise CitationError("稿件至少包含一段材料（图文或文字）", code="ITEMS_REQUIRED")
        with self.store.mutate() as state:
            case = _find_case(state, payload.case_id)
            license_doc = _find_license(state, next(
                (l["id"] for l in state["licenses"] if l["case_id"] == case["id"]), LICENSE_ID))
            items = [_normalize_item(it.model_dump(), i) for i, it in enumerate(payload.items)]
            check_rows = authorization_check_at_submit(license_doc, items)
            full_gate = evaluate_items(case, license_doc, items)
            hard_failures = [
                row for row in check_rows
                if any(r["status"] != "authorized" for r in row["results"])
            ]
            if hard_failures:
                return {
                    "ok": False,
                    "message": "稿件提交时授权核对未通过：存在未被当前可引用许可授权的片段，不能送审。",
                    "authorization_check": check_rows,
                    "gate": full_gate,
                }
            state["seq"]["receipt"] += 1
            receipt_no = f"SX-{today_compact()}-{state['seq']['receipt']:03d}"
            reviewer = (payload.reviewer or REVIEWER_NAME).strip()
            current_v = _latest_version(license_doc)["version"]
            version = {
                "version_no": 1,
                "submitted_at": now_str(),
                "submitted_by": editor,
                "status": "送审排队",
                "note": payload.note or "编辑提交送审，审核版本与当时许可快照锁定",
                "license_version": current_v,
                "items": items,
                "submit_authorization": {
                    "checked_at": now_str(),
                    "license_id": license_doc["id"],
                    "license_version": current_v,
                    "results": check_rows,
                    "gate": full_gate,
                    "note": "送审时读取违规档案发出的可引用许可，逐段核对授权并锁定版本。",
                },
                "approvals": [],
                "attempts": [],
            }
            receipt = {
                "receipt_no": receipt_no,
                "campaign_id": payload.campaign_id,
                "campaign_title": None,
                "title": title,
                "editor": editor,
                "reviewer": reviewer,
                "case_id": case["id"],
                "license_id": license_doc["id"],
                "claim_id": payload.claim_id,
                "created_at": now_str(),
                "current_version": 1,
                "status": "送审排队",
                "published": False,
                "versions": [version],
                "events": [{"at": now_str(), "actor": editor, "action": "submit_version",
                            "target": "v1", "detail": "提交送审并锁定审核版本 v1"}],
            }
            if payload.campaign_id is not None:
                campaign = main_store.find("propaganda_camp", payload.campaign_id)
                if campaign:
                    receipt["campaign_title"] = campaign.get("活动主题")
            if payload.claim_id:
                claim = next((c for c in state["claims"] if c["id"] == payload.claim_id), None)
                if claim:
                    claim["receipt_no"] = receipt_no
                    claim["status"] = "已用于送审"
            state["receipts"].append(receipt)
            _add_event(state, editor, "submit", receipt_no,
                       f"提交宣传稿送审（{len(items)} 段材料），凭条 {receipt_no}，锁定 v1")
            readiness = build_readiness(state, receipt, 1)
        return {
            "ok": True,
            "message": f"送审成功：凭条 {receipt_no}，审核版本 v1 已锁定；提交时授权核对全部通过。",
            "receipt": receipt,
            "authorization_check": check_rows,
            "readiness": readiness,
        }

    def add_version(self, receipt_no: str, payload: NewVersionPayload) -> dict[str, Any]:
        editor = (payload.editor or "").strip()
        if not editor:
            raise CitationError("请填写递交人姓名", code="EDITOR_REQUIRED")
        if not payload.items:
            raise CitationError("新版本至少包含一段材料", code="ITEMS_REQUIRED")
        with self.store.mutate() as state:
            receipt = _find_receipt(state, receipt_no)
            case = _find_case(state, receipt["case_id"])
            license_doc = _find_license(state, receipt["license_id"])
            items = [_normalize_item(it.model_dump(), i) for i, it in enumerate(payload.items)]
            check_rows = authorization_check_at_submit(license_doc, items)
            hard_failures = [row for row in check_rows
                              if any(r["status"] != "authorized" for r in row["results"])]
            if hard_failures:
                return {
                    "ok": False,
                    "message": "新版本授权核对未通过：含当前许可已收回或不存在的片段，撤回片段不能随稿递交。",
                    "authorization_check": check_rows,
                    "gate": evaluate_items(case, license_doc, items),
                }
            new_vn = receipt["current_version"] + 1
            current_v = _latest_version(license_doc)["version"]
            version = {
                "version_no": new_vn,
                "submitted_at": now_str(),
                "submitted_by": editor,
                "status": "送审排队",
                "note": payload.note or "从送审凭条重新打开表单后递交的续报版本",
                "license_version": current_v,
                "items": items,
                "submit_authorization": {
                    "checked_at": now_str(),
                    "license_id": license_doc["id"],
                    "license_version": current_v,
                    "results": check_rows,
                    "note": "续报递交时重新读取当前可引用许可并核对授权。",
                },
                "approvals": [],
                "attempts": [],
            }
            receipt["versions"].append(version)
            receipt["current_version"] = new_vn
            receipt["status"] = "送审排队"
            receipt["events"].append({
                "at": now_str(), "actor": editor, "action": "reopen_and_submit_version",
                "target": f"v{new_vn}",
                "detail": f"从凭条重新打开表单，递交 {len(items)} 段材料的新版本",
            })
            _add_event(state, editor, "submit_version", receipt_no,
                       f"从凭条重新打开表单并递交 v{new_vn}（{len(items)} 段材料）")
            readiness = build_readiness(state, receipt, new_vn)
        return {
            "ok": True,
            "message": f"已从凭条 {receipt_no} 重新打开表单并递交 v{new_vn}；请核对可发布材料与重新签认人。",
            "receipt": receipt,
            "readiness": readiness,
        }

    def readiness(self, receipt_no: str, version_no: int | None = None) -> dict[str, Any]:
        state = self.store.load()
        receipt = _find_receipt(state, receipt_no)
        return {"ok": True, "readiness": build_readiness(state, receipt, version_no)}

    def approve(self, receipt_no: str, payload: ApprovePayload) -> dict[str, Any]:
        actor = (payload.actor or "").strip()
        if not actor:
            raise CitationError("请填写审核员姓名", code="REVIEWER_REQUIRED")
        with self.store.mutate() as state:
            receipt = _find_receipt(state, receipt_no)
            if actor != receipt["reviewer"]:
                raise CitationError(
                    f"「{actor}」不是凭条 {receipt_no} 的原审核员「{receipt['reviewer']}」；"
                    "已送审稿件只能由指定的原审核人员办理批准与查验。",
                    code="NOT_ORIGINAL_REVIEWER", status=403,
                    extra={"original_reviewer": receipt["reviewer"]})
            version = _find_version(receipt, payload.version_no)
            decision = (payload.decision or "approve").strip()
            if decision not in ("approve", "return"):
                raise CitationError("decision 只能是 approve 或 return", code="BAD_DECISION")
            case = _find_case(state, receipt["case_id"])
            license_doc = _find_license(state, receipt["license_id"])
            gate = evaluate_items(case, license_doc, version.get("items", []))
            blocked = [m for m in gate if not m["publishable"]]
            attempt_id = f"ATT-{len(version.get('attempts', [])) + 1:03d}"
            attempt = {
                "id": attempt_id,
                "at": now_str(),
                "actor": actor,
                "version_no": version["version_no"],
                "decision": decision,
                "comment": payload.comment or "",
                "basis": {
                    "locked_version": version["version_no"],
                    "locked_license_version": version.get("license_version"),
                    "current_license_version": _latest_version(license_doc)["version"],
                    "content_basis": "以送审时实际锁定的审核版本内容为依据",
                },
                "gate": gate,
            }
            version.setdefault("attempts", []).append(attempt)

            if decision == "return":
                attempt["result"] = "returned"
                version["status"] = "已退回"
                receipt["status"] = "待补正"
                receipt["events"].append({"at": now_str(), "actor": actor, "action": "return",
                                          "target": f"v{version['version_no']}",
                                          "detail": payload.comment or "审核员退回补正"})
                _add_event(state, actor, "return", receipt_no,
                           f"退回 v{version['version_no']}：{payload.comment or '需补正'}")
                return {"ok": True, "message": f"原审核员 {actor} 已退回凭条 {receipt_no} v{version['version_no']}",
                        "receipt": receipt, "attempt": attempt}

            if blocked:
                attempt["result"] = "blocked"
                attempt["blocked_item_keys"] = [m["item_key"] for m in blocked]
                receipt["events"].append({
                    "at": now_str(), "actor": actor, "action": "approve_blocked",
                    "target": f"v{version['version_no']}",
                    "detail": f"批准尝试被闸门拦截：{[m['item_key'] for m in blocked]} 不可发布",
                })
                _add_event(state, actor, "approve_blocked", receipt_no,
                           f"尝试批准 v{version['version_no']}，{len(blocked)} 处材料因许可收回/隐私待查被拦截")
                readiness = build_readiness(state, receipt, version["version_no"])
                return {
                    "ok": False,
                    "code": "APPROVAL_GATE_BLOCKED",
                    "message": (
                        f"原审核员 {actor} 以锁定的 v{version['version_no']} 为依据办理批准，"
                        f"但当前许可 v{_latest_version(license_doc)['version']} 下有 {len(blocked)} 处材料"
                        "不可发布：撤回片段不能随已排队旧稿发布。请从凭条重新打开表单，"
                        "仅递交仍可公开的匿名结论段。"
                    ),
                    "receipt": receipt,
                    "attempt": attempt,
                    "gate": gate,
                    "readiness": readiness,
                }

            state["seq"]["approval"] += 1
            approval_id = f"APR-{today_compact()}-{state['seq']['approval']:03d}"
            current_v = _latest_version(license_doc)["version"]
            fragment_ids = sorted({fid for m in gate for fid in m["fragment_refs"]})
            approval = {
                "id": approval_id,
                "at": now_str(),
                "actor": actor,
                "decision": "approved",
                "version_no": version["version_no"],
                "comment": payload.comment or "按实际锁定版本与当前有效许可范围批准",
                "approved_scope": {
                    "license_id": license_doc["id"],
                    "license_version": current_v,
                    "locked_license_version": version.get("license_version"),
                    "item_keys": [m["item_key"] for m in gate],
                    "fragment_ids": fragment_ids,
                    "scope_summary": (
                        f"批准凭条 {receipt_no} v{version['version_no']} 的 "
                        f"{len(gate)} 段材料（{ '、'.join(m['item_key'] for m in gate) }）；"
                        f"授权依据为许可 {license_doc['id']} v{current_v} 的当前准用范围，"
                        "全部片段经核对为授权且无复议待查敏感信息。"
                    ),
                    "published": False,
                },
            }
            version["approvals"].append(approval)
            version["status"] = "已批准"
            receipt["status"] = "已批准"
            receipt["events"].append({"at": now_str(), "actor": actor, "action": "approve",
                                      "target": f"v{version['version_no']}",
                                      "detail": f"批准 v{version['version_no']}，签认 {approval_id}"})
            _add_event(state, actor, "approve", receipt_no,
                      f"批准 {receipt_no} v{version['version_no']}（{approval_id}）")
            readiness = build_readiness(state, receipt, version["version_no"])
        return {
            "ok": True,
            "message": f"原审核员 {actor} 已批准凭条 {receipt_no} v{version['version_no']}，批准范围已留档可回查。",
            "receipt": receipt,
            "approval": approval,
            "readiness": readiness,
        }

    # -- 原审核员回查 -------------------------------------------------------

    def reviewer_archive(self, reviewer: str) -> dict[str, Any]:
        name = (reviewer or REVIEWER_NAME).strip()
        state = self.store.load()
        receipts = [r for r in state["receipts"] if r["reviewer"] == name]
        receipts.sort(key=lambda r: r["created_at"], reverse=True)
        items = []
        for receipt in receipts:
            versions = []
            for v in receipt["versions"]:
                versions.append({
                    "version_no": v["version_no"],
                    "submitted_at": v.get("submitted_at"),
                    "submitted_by": v.get("submitted_by"),
                    "status": v.get("status"),
                    "license_version": v.get("license_version"),
                    "items": v.get("items", []),
                    "approvals": v.get("approvals", []),
                    "attempts": v.get("attempts", []),
                })
            items.append({
                "receipt_no": receipt["receipt_no"],
                "title": receipt["title"],
                "editor": receipt["editor"],
                "status": receipt["status"],
                "created_at": receipt["created_at"],
                "current_version": receipt["current_version"],
                "versions": versions,
            })
        return {
            "ok": True,
            "reviewer": name,
            "total": len(items),
            "items": items,
            "message": f"原审核员「{name}」可查验 {len(items)} 份已送审稿件及其当时批准范围。",
        }


citation_service = CitationService()
