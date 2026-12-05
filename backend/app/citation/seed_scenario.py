"""案例引用审批的剧情种子数据。

数据对应验收场景的开场状态：
- 违规档案 #1（松岭东坡村三组焚烧秸秆案）已进入复议，复议信息仍待查；
- 承办人孙救火（即违规记录里的“执法人员”）已发出可引用许可 v1，
  含可定位地点片段、当事人姓名片段和一段匿名结论；
- 承办人已明确委托复议复核人周复明办理本案的引用授权；
- 编辑林晓宣已领用片段并提交旧宣传稿送审，凭条 SX-20261205-001，
  v1 审核版本已锁定，其中有一处待审核员批准的已有现场图文；
- 原审核员沈国审此前已查验并批准过历史送审 SX-20261201-007（批准范围留档）。

许可缩小（收回地点/姓名、保留匿名结论）不在种子里预演，
由“承办提交缩小准用范围请求”动作在运行时生成许可 v2 与范围复核单。
"""
from __future__ import annotations

from typing import Any

# 角色花名册（无登录体系，操作人以姓名作为身份凭证，授权按本案名单核验）
EDITOR_NAME = "林晓宣"          # 宣传编辑
HANDLER_NAME = "孙救火"         # 违规档案承办人 / 执法人员（violate_record #1）
REVIEWER_NAME = "沈国审"        # 宣传稿件原审核员
ENTRUSTED_REVIEWER_NAME = "周复明"  # 本案获明确委托的复议复核人

CASE_ID = "CITE-CASE-2026-001"
LICENSE_ID = "LIC-CITE-001"
RECEIPT_OLD = "SX-20261205-001"   # 排队中的旧宣传稿凭条（锁定 v1）
RECEIPT_HISTORY = "SX-20261201-007"  # 原审核员已批准的历史稿件
CLAIM_OLD = "CLAIM-20261205-001"

FRAG_LOC = "FRAG-LOC-01"     # 可定位地点
FRAG_NAME = "FRAG-NAME-01"   # 当事人姓名
FRAG_CONC = "FRAG-CONC-01"   # 匿名结论（可继续公开）


def _fragment(
    fragment_id: str,
    *,
    kind: str,
    title: str,
    text: str,
    anonymized: bool,
    identifying: bool,
    tokens: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "fragment_id": fragment_id,
        "kind": kind,  # locatable_location | party_identity | anonymous_conclusion
        "title": title,
        "text": text,
        "anonymized": anonymized,
        "identifying": identifying,
        "privacy_tokens": tokens or [],
    }


def build_seed_state() -> dict[str, Any]:
    loc_fragment = _fragment(
        FRAG_LOC,
        kind="locatable_location",
        title="违规地点片段（可单独定位）",
        text="违规地点：松岭林区东坡村三组，林缘50米处。",
        anonymized=False,
        identifying=True,
        tokens=["东坡村三组", "东坡村"],
    )
    name_fragment = _fragment(
        FRAG_NAME,
        kind="party_identity",
        title="当事人身份片段（含姓名）",
        text="当事人：村民周某。",
        anonymized=False,
        identifying=True,
        tokens=["周某", "村民周某"],
    )
    conc_fragment = _fragment(
        FRAG_CONC,
        kind="anonymous_conclusion",
        title="匿名结论段（隐去姓名与定位，可继续公开）",
        text=(
            "一起森林防火期内林缘违规用火的复议案例结论显示：当事人因在林缘地带"
            "焚烧秸秆被依法处罚，经执法普法教育后认错悔错，并书面承诺严格遵守"
            "野外用火规定。该案警示广大群众：森林防火期内，林缘、田间焚烧秸秆"
            "同样属于违规用火，情节严重的将依法追究责任。"
        ),
        anonymized=True,
        identifying=False,
        tokens=[],
    )
    all_fragments = [loc_fragment, name_fragment, conc_fragment]

    case: dict[str, Any] = {
        "id": CASE_ID,
        "violate_record_id": 1,
        "violate_ref": "violate_record#1",
        "title": "松岭东坡村三组焚烧秸秆复议案例",
        "case_category": "复议案例",
        "violation_behavior": "林缘50米内焚烧秸秆",
        "location_text": "松岭林区东坡村三组",
        "party_text": "村民周某",
        "handler_name": HANDLER_NAME,
        "handler_title": "违规档案承办人、该案执法人员",
        "reconsider_status": "复议中",
        "reconsider_info_pending": True,
        "privacy_rule": (
            "复议信息仍待查期间，不得把当事人姓名和能单独定位当事人的地点"
            "带入可发布稿件；仅可使用已匿名化的结论片段。"
        ),
        "forbidden_privacy_tokens": ["周某", "村民周某", "东坡村三组", "东坡村"],
        "entrustments": [
            {
                "id": "ENT-20261201-01",
                "case_id": CASE_ID,
                "reviewer_name": ENTRUSTED_REVIEWER_NAME,
                "role": "复议复核人",
                "granted_by": HANDLER_NAME,
                "granted_at": "2026-12-01 10:20:00",
                "scope": "仅本案：案例片段领用授权、许可更正与准用范围复核",
                "reason": "复议案件复核需要，承办人对本案引用公开口径作明确委托",
            }
        ],
        "created_at": "2026-12-01 09:00:00",
    }

    license_doc: dict[str, Any] = {
        "id": LICENSE_ID,
        "case_id": CASE_ID,
        "title": "松岭东坡焚烧秸秆复议案例可引用许可",
        "issued_by": HANDLER_NAME,
        "issued_by_role": "违规档案承办人",
        "current_version": 1,
        "updated_at": "2026-12-01 13:00:00",
        "versions": [
            {
                "version": 1,
                "issued_at": "2026-12-01 13:00:00",
                "issued_by": HANDLER_NAME,
                "change": "initial",
                "note": "承办人首次开放本案案例片段，供秋季森林防火宣传警示教育领用。",
                "scope_summary": "授权公开：可定位地点片段、当事人姓名片段、匿名结论段。",
                "fragments": [
                    {**loc_fragment, "status": "authorized",
                     "authorized_at": "2026-12-01 13:00:00", "decision_note": "承办人初次授权公开"},
                    {**name_fragment, "status": "authorized",
                     "authorized_at": "2026-12-01 13:00:00", "decision_note": "承办人初次授权公开"},
                    {**conc_fragment, "status": "authorized",
                     "authorized_at": "2026-12-01 13:00:00", "decision_note": "匿名结论，授权公开"},
                ],
            }
        ],
    }

    # 旧稿 v1 锁定内容：一处已有图文（引用可定位地点）+ 姓名段 + 匿名结论段。
    old_items = [
        {
            "item_key": "ITM-01",
            "content_type": "image_text",
            "title": "东坡村三组焚烧秸秆现场图文（整改前）",
            "text": "图为松岭林区东坡村三组林缘50米处焚烧秸秆现场，田边灰烬与未燃尽秸秆清晰可见。",
            "image_desc": "执法现场照片：田边秸秆焚烧痕迹，背景为松岭东坡林缘",
            "image_placeholder": "配图占位：执法承办提供的现场照片（受控素材）",
            "fragment_refs": [FRAG_LOC],
            "citation_text": loc_fragment["text"],
            "note": "审核员正要批准的一处已有图文",
        },
        {
            "item_key": "ITM-02",
            "content_type": "text",
            "title": "当事人处理情况",
            "text": "当事人村民周某因在林缘焚烧秸秆被予以警告并处罚款200元，经宣传教育后认识到错误。",
            "image_desc": "",
            "fragment_refs": [FRAG_NAME],
            "citation_text": name_fragment["text"],
            "note": "",
        },
        {
            "item_key": "ITM-03",
            "content_type": "text",
            "title": "复议案例匿名结论",
            "text": conc_fragment["text"],
            "image_desc": "",
            "fragment_refs": [FRAG_CONC],
            "citation_text": conc_fragment["text"],
            "note": "匿名结论段",
        },
    ]

    old_receipt: dict[str, Any] = {
        "receipt_no": RECEIPT_OLD,
        "campaign_id": 3,
        "campaign_title": "入户宣传+用火安全检查",
        "title": "秋季防火警示案例稿（松岭东坡焚烧秸秆案）",
        "editor": EDITOR_NAME,
        "reviewer": REVIEWER_NAME,
        "case_id": CASE_ID,
        "license_id": LICENSE_ID,
        "claim_id": CLAIM_OLD,
        "created_at": "2026-12-05 09:05:00",
        "current_version": 1,
        "status": "送审排队",
        "versions": [
            {
                "version_no": 1,
                "submitted_at": "2026-12-05 09:05:00",
                "submitted_by": EDITOR_NAME,
                "status": "送审排队",
                "note": "编辑领到复议案例片段后提交送审；版本与当时许可 v1 一并锁定。",
                "license_version": 1,
                "items": old_items,
                "submit_authorization": {
                    "checked_at": "2026-12-05 09:05:00",
                    "license_id": LICENSE_ID,
                    "license_version": 1,
                    "results": [
                        {"item_key": "ITM-01", "fragment_refs": [FRAG_LOC], "status": "authorized"},
                        {"item_key": "ITM-02", "fragment_refs": [FRAG_NAME], "status": "authorized"},
                        {"item_key": "ITM-03", "fragment_refs": [FRAG_CONC], "status": "authorized"},
                    ],
                    "note": "提交时逐段核对违规档案发出的可引用许可，全部为授权状态。",
                },
                "approvals": [],
                "attempts": [],
            }
        ],
        "events": [
            {"at": "2026-12-05 08:50:00", "actor": EDITOR_NAME, "action": "claim",
             "target": CLAIM_OLD, "detail": "从受控入口领用本案三个案例片段"},
            {"at": "2026-12-05 09:05:00", "actor": EDITOR_NAME, "action": "submit_version",
             "target": "v1", "detail": "提交旧宣传稿送审，锁定审核版本 v1 与许可 v1 快照"},
        ],
    }

    # 历史已批准稿件：原审核员沈国审 2026-12-02 批准，批准范围留档，供回查。
    history_items = [
        {
            "item_key": "ITM-H1",
            "content_type": "image_text",
            "title": "周报第4期：违规用火现场图",
            "text": "松岭林区东坡村三组林缘发现焚烧秸秆痕迹，执法人员现场查处。",
            "image_desc": "现场查处照片",
            "image_placeholder": "配图占位",
            "fragment_refs": [FRAG_LOC],
            "citation_text": loc_fragment["text"],
            "note": "",
        },
        {
            "item_key": "ITM-H2",
            "content_type": "text",
            "title": "处罚结果",
            "text": "村民周某被处罚款200元并接受普法教育。",
            "image_desc": "",
            "fragment_refs": [FRAG_NAME],
            "citation_text": name_fragment["text"],
            "note": "",
        },
        {
            "item_key": "ITM-H3",
            "content_type": "text",
            "title": "案例警示结论",
            "text": conc_fragment["text"],
            "image_desc": "",
            "fragment_refs": [FRAG_CONC],
            "citation_text": conc_fragment["text"],
            "note": "",
        },
    ]
    history_receipt: dict[str, Any] = {
        "receipt_no": RECEIPT_HISTORY,
        "campaign_id": 1,
        "campaign_title": "秋季森林防火宣传月",
        "title": "防火警示案例周报第4期",
        "editor": EDITOR_NAME,
        "reviewer": REVIEWER_NAME,
        "case_id": CASE_ID,
        "license_id": LICENSE_ID,
        "claim_id": None,
        "created_at": "2026-12-01 14:00:00",
        "current_version": 1,
        "status": "已批准",
        "published": True,
        "versions": [
            {
                "version_no": 1,
                "submitted_at": "2026-12-01 14:00:00",
                "submitted_by": EDITOR_NAME,
                "status": "已批准",
                "note": "周报案例稿",
                "license_version": 1,
                "items": history_items,
                "submit_authorization": {
                    "checked_at": "2026-12-01 14:00:00",
                    "license_id": LICENSE_ID,
                    "license_version": 1,
                    "results": [
                        {"item_key": "ITM-H1", "fragment_refs": [FRAG_LOC], "status": "authorized"},
                        {"item_key": "ITM-H2", "fragment_refs": [FRAG_NAME], "status": "authorized"},
                        {"item_key": "ITM-H3", "fragment_refs": [FRAG_CONC], "status": "authorized"},
                    ],
                    "note": "提交时许可 v1 全部授权",
                },
                "approvals": [
                    {
                        "id": "APR-20261202-007",
                        "at": "2026-12-02 09:30:00",
                        "actor": REVIEWER_NAME,
                        "decision": "approved",
                        "version_no": 1,
                        "comment": "材料与送审锁定版本及当时许可范围一致，同意按批准范围发布。",
                        "approved_scope": {
                            "license_id": LICENSE_ID,
                            "license_version": 1,
                            "item_keys": ["ITM-H1", "ITM-H2", "ITM-H3"],
                            "fragment_ids": [FRAG_LOC, FRAG_NAME, FRAG_CONC],
                            "scope_summary": (
                                "按许可 v1 批准：可发布含“松岭林区东坡村三组”定位的现场图文、"
                                "含“村民周某”的处理情况段，以及匿名结论段。"
                            ),
                            "published": True,
                        },
                    }
                ],
                "attempts": [],
            }
        ],
        "events": [
            {"at": "2026-12-01 14:00:00", "actor": EDITOR_NAME, "action": "submit_version",
             "target": "v1", "detail": "提交周报第4期送审"},
            {"at": "2026-12-02 09:30:00", "actor": REVIEWER_NAME, "action": "approve",
             "target": "v1", "detail": "原审核员按锁定版本与许可 v1 范围批准发布"},
        ],
    }

    seed_claim: dict[str, Any] = {
        "id": CLAIM_OLD,
        "case_id": CASE_ID,
        "license_id": LICENSE_ID,
        "license_version": 1,
        "editor": EDITOR_NAME,
        "campaign_id": 3,
        "claimed_at": "2026-12-05 08:50:00",
        "purpose": "秋季防火警示案例稿（松岭东坡焚烧秸秆案）",
        "fragment_ids": [FRAG_LOC, FRAG_NAME, FRAG_CONC],
        "fragments": [
            {"fragment_id": f["fragment_id"], "kind": f["kind"], "title": f["title"],
             "text": f["text"], "anonymized": f["anonymized"], "identifying": f["identifying"]}
            for f in all_fragments
        ],
        "receipt_no": RECEIPT_OLD,
        "status": "已用于送审",
    }

    return {
        "schema": "citation-scenario/v1",
        "seq": {"claim": 1, "receipt": 1, "scope_review": 0, "approval": 1, "event": 0},
        "people": {
            "editor": {"name": EDITOR_NAME, "role": "宣传编辑/宣传人员"},
            "handler": {"name": HANDLER_NAME, "role": "违规档案承办人、执法人员"},
            "reviewer": {"name": REVIEWER_NAME, "role": "宣传稿件审核员（原审核员）"},
            "entrusted_reviewer": {"name": ENTRUSTED_REVIEWER_NAME, "role": "复议复核人（本案获明确委托）"},
        },
        "cases": [case],
        "licenses": [license_doc],
        "claims": [seed_claim],
        "receipts": [old_receipt, history_receipt],
        "scope_reviews": [],
        "events": [
            {"id": "EVT-00001", "at": "2026-12-01 10:20:00", "actor": HANDLER_NAME,
             "action": "entrust", "target": "ENT-20261201-01",
             "detail": "承办人明确委托周复明办理本案引用授权与范围复核"},
            {"id": "EVT-00002", "at": "2026-12-01 13:00:00", "actor": HANDLER_NAME,
             "action": "issue_license", "target": LICENSE_ID,
             "detail": "发出可引用许可 v1，开放地点、姓名、匿名结论三个片段"},
            {"id": "EVT-00003", "at": "2026-12-02 09:30:00", "actor": REVIEWER_NAME,
             "action": "approve", "target": RECEIPT_HISTORY,
             "detail": "原审核员按当时批准范围批准周报第4期"},
            {"id": "EVT-00004", "at": "2026-12-05 08:50:00", "actor": EDITOR_NAME,
             "action": "claim", "target": CLAIM_OLD,
             "detail": "编辑从受控入口领用复议案例片段"},
            {"id": "EVT-00005", "at": "2026-12-05 09:05:00", "actor": EDITOR_NAME,
             "action": "submit", "target": RECEIPT_OLD,
             "detail": "旧宣传稿送审排队，锁定审核版本 v1"},
        ],
    }
