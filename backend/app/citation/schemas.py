"""案例引用审批接口的请求契约。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ClaimPayload(BaseModel):
    editor: str = Field(default="", description="领用片段的宣传编辑姓名")
    case_id: str | None = None
    campaign_id: int | None = None
    fragment_ids: list[str] = Field(default_factory=list)
    purpose: str | None = None


class DraftItemPayload(BaseModel):
    item_key: str | None = None
    content_type: str = "text"  # text | image_text
    title: str = ""
    text: str = ""
    image_desc: str = ""
    image_placeholder: str = ""
    fragment_id: str | None = None
    fragment_refs: list[str] = Field(default_factory=list)
    citation_text: str = ""
    note: str = ""


class SubmitDraftPayload(BaseModel):
    title: str
    editor: str
    reviewer: str | None = None
    case_id: str | None = None
    campaign_id: int | None = None
    claim_id: str | None = None
    note: str | None = None
    items: list[DraftItemPayload] = Field(default_factory=list)


class NewVersionPayload(BaseModel):
    editor: str
    items: list[DraftItemPayload] = Field(default_factory=list)
    note: str | None = None


class ApprovePayload(BaseModel):
    actor: str = ""
    version_no: int | None = None
    decision: str = "approve"  # approve | return
    comment: str | None = None


class NarrowPayload(BaseModel):
    actor: str = ""
    reason: str = ""
    withdraw_fragment_ids: list[str] = Field(default_factory=list)
    retain_fragment_ids: list[str] = Field(default_factory=list)
    # 可选：逐片段显式决定 [{fragment_id, decision: authorized|withdrawn, note}]
    scope: list[dict[str, Any]] = Field(default_factory=list)
    create_scope_review: bool = True


class ScopeReviewPayload(BaseModel):
    actor: str = ""
    case_id: str | None = None
    fragment_ids: list[str] = Field(default_factory=list)
    reason: str = ""
    narrow: bool = False
    withdraw_fragment_ids: list[str] = Field(default_factory=list)


class ResolveReviewPayload(BaseModel):
    actor: str = ""
    conclusion: str = ""


class ResetPayload(BaseModel):
    confirm: bool = True
