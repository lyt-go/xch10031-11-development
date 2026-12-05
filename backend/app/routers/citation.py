"""案例引用审批专用路由。

挂载在 /api/citation 下，并在统一资源路由 /api/{module} 之前注册，
避免 /api/citation 被通用模块分派吞掉。
"""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.citation.schemas import (
    ApprovePayload,
    ClaimPayload,
    NewVersionPayload,
    NarrowPayload,
    ResolveReviewPayload,
    ResetPayload,
    ScopeReviewPayload,
    SubmitDraftPayload,
)
from app.citation.service import citation_service

router = APIRouter(prefix="/api/citation", tags=["案例引用审批"])


@router.get("/scenario")
def scenario() -> dict:
    """返回剧情角色、案例、当前许可、凭条与编排步骤，便于发现与演练。"""
    return citation_service.scenario()


@router.post("/reset")
def reset_scenario(_: ResetPayload | None = None) -> dict:
    """把案例引用审批数据恢复为验收开场种子（供反复演练）。"""
    return citation_service.reset()


# -- 违规档案案例与受控片段入口 -------------------------------------------

@router.get("/cases")
def list_cases() -> dict:
    return citation_service.list_cases()


@router.get("/cases/{case_id}")
def get_case(case_id: str) -> dict:
    return citation_service.get_case(case_id)


@router.get("/cases/{case_id}/fragments")
def available_fragments(
    case_id: str,
    actor: str | None = Query(default=None),
    include_withdrawn: bool = Query(default=False),
) -> dict:
    return citation_service.available_fragments(case_id, actor, include_withdrawn)


# -- 编辑领用 -------------------------------------------------------------

@router.get("/claims")
def list_claims() -> dict:
    return citation_service.list_claims()


@router.post("/claims")
def create_claim(payload: ClaimPayload) -> dict:
    return citation_service.create_claim(payload)


# -- 可引用许可、更正与范围复核 -------------------------------------------

@router.get("/licenses")
def list_licenses(case_id: str | None = Query(default=None)) -> dict:
    return citation_service.list_licenses(case_id)


@router.get("/licenses/{license_id}")
def get_license(license_id: str) -> dict:
    return citation_service.get_license(license_id)


@router.post("/licenses/{license_id}/narrow")
def narrow_license(license_id: str, payload: NarrowPayload) -> dict:
    return citation_service.narrow_license(license_id, payload)


@router.get("/fragments/{fragment_id}/usage")
def fragment_usage(fragment_id: str) -> dict:
    return citation_service.fragment_usage(fragment_id)


@router.get("/scope-reviews")
def list_scope_reviews() -> dict:
    return citation_service.list_scope_reviews()


@router.post("/scope-reviews")
def create_scope_review(payload: ScopeReviewPayload) -> dict:
    return citation_service.create_scope_review(payload)


@router.post("/scope-reviews/{review_id}/resolve")
def resolve_scope_review(review_id: str, payload: ResolveReviewPayload) -> dict:
    return citation_service.resolve_scope_review(review_id, payload)


# -- 宣传送审凭条、版本、核对与批准 ---------------------------------------

@router.get("/receipts")
def list_receipts() -> dict:
    return citation_service.list_receipts()


@router.post("/receipts")
def create_receipt(payload: SubmitDraftPayload) -> dict:
    return citation_service.create_receipt(payload)


@router.get("/receipts/{receipt_no}")
def get_receipt(receipt_no: str) -> dict:
    return citation_service.get_receipt(receipt_no)


@router.get("/receipts/{receipt_no}/reopen")
def reopen_form(receipt_no: str, version_no: int | None = Query(default=None)) -> dict:
    return citation_service.reopen_form(receipt_no, version_no)


@router.post("/receipts/{receipt_no}/versions")
def add_version(receipt_no: str, payload: NewVersionPayload) -> dict:
    return citation_service.add_version(receipt_no, payload)


@router.get("/receipts/{receipt_no}/readiness")
def readiness(receipt_no: str, version_no: int | None = Query(default=None)) -> dict:
    return citation_service.readiness(receipt_no, version_no)


@router.post("/receipts/{receipt_no}/approve")
def approve(receipt_no: str, payload: ApprovePayload) -> dict:
    return citation_service.approve(receipt_no, payload)


# -- 原审核员回查 ---------------------------------------------------------

@router.get("/reviewer-archive")
def reviewer_archive_query(reviewer: str = Query(default="沈国审")) -> dict:
    return citation_service.reviewer_archive(reviewer)


@router.get("/reviewer-archive/{reviewer}")
def reviewer_archive_path(reviewer: str) -> dict:
    return citation_service.reviewer_archive(reviewer)
