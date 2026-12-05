"""案例引用审批剧情端到端自检（纯标准库，需先启动后端）。

用法：
    cd backend && .venv/bin/python scripts/check_citation_scenario.py
    CITATION_BASE=http://127.0.0.1:8000 python scripts/check_citation_scenario.py
脚本开头会调用 /api/citation/reset 恢复验收种子，共 55 项断言。
"""
#!/usr/bin/env python3
"""按验收剧情对案例引用审批接口做端到端断言（纯标准库 urllib）。"""
import json
import os
import sys
import urllib.request
import urllib.error
from urllib.parse import quote

BASE = os.environ.get("CITATION_BASE", "http://127.0.0.1:8000").rstrip("/")
PASS, FAIL = [], []


def call(method, path, body=None, expect_status=None):
    url = BASE + quote(path, safe="/?&=%")
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.status
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        status = e.code
        payload = json.loads(e.read().decode("utf-8"))
    if expect_status and status != expect_status:
        raise AssertionError(f"{method} {path} expected HTTP {expect_status}, got {status}: {payload}")
    return status, payload


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f" :: {detail}" if detail and not cond else ""))


def jget(path):
    return call("GET", path)[1]


# 0. 健康 & 通用模块未受影响
st, health = call("GET", "/api/health")
check("health ok", st == 200 and health.get("ok") is True, str(health))
st, pc = call("GET", "/api/propaganda_camp?size=5")
check("generic propaganda list intact", st == 200 and pc.get("total") == 3, str(pc)[:200])
st, vr = call("GET", "/api/violate_record?size=5")
check("generic violate list intact", st == 200 and vr.get("total") == 3, str(vr)[:200])

# 1. 重置到开场种子
sc = call("POST", "/api/citation/reset", {"confirm": True})[1]
check("reset scenario", sc.get("ok") is True)
canon = sc["canonical"]
OLD = canon["old_receipt"]; HIST = canon["history_receipt"]
check("canonical ids", OLD == "SX-20261205-001" and HIST == "SX-20261201-007", str(canon))

# 2. 受控入口：v1 三个授权片段
fr = jget(f"/api/citation/cases/{canon['case_id']}/fragments")
fids = {f["fragment_id"]: f for f in fr["fragments"]}
check("controlled entry shows 3 authorized fragments", len(fr["fragments"]) == 3,
      f"got {[f['fragment_id'] for f in fr['fragments']]}")
check("anonymous conclusion present", "FRAG-CONC-01" in fids and fids["FRAG-CONC-01"]["anonymized"] is True)
check("license v1 read by entry", fr["license"]["version"] == 1 and fr["license"]["issued_by"] == "孙救火")

# 3. 授权核验：无关人员不能更正许可
st, denied = call("POST", "/api/citation/licenses/LIC-CITE-001/narrow", {
    "actor": "外人甲", "reason": "测试越权",
    "withdraw_fragment_ids": ["FRAG-LOC-01"]}, expect_status=403)
check("non-authorizer rejected 403", denied.get("ok") is False and denied.get("code") == "NOT_AUTHORIZED",
      str(denied)[:200])

# 委托复核人也可以授权/更正（用周复明做一次独立核验：先 reset 不必，直接验证其身份可通过授权——
# 这里用 scope-reviews 的轻量发起验证委托身份，不改变许可）
st, rev = call("POST", "/api/citation/scope-reviews", {
    "actor": "周复明", "reason": "委托复核人核对片段使用情况",
    "fragment_ids": ["FRAG-CONC-01"]}, expect_status=200)
check("entrusted reviewer can initiate scope review", rev.get("ok") is True and rev["scope_review"]["requested_by_identity"] == "entrusted_reviewer",
      str(rev)[:200])
call("POST", f"/api/citation/scope-reviews/{rev['scope_review']['id']}/resolve",
     {"actor": "周复明", "conclusion": "已核对匿名结论使用情况，无越界"})

# 4. 承办人提交缩小准用范围请求 → 许可 v2 + 范围复核 + 受影响稿件
st, narrow = call("POST", "/api/citation/licenses/LIC-CITE-001/narrow", {
    "actor": "孙救火",
    "reason": "复议信息仍待查，收回可定位地点与当事人姓名，仅允许匿名结论继续使用",
    "withdraw_fragment_ids": ["FRAG-LOC-01", "FRAG-NAME-01"],
    "retain_fragment_ids": ["FRAG-CONC-01"],
})
check("narrow ok", narrow.get("ok") is True, str(narrow)[:300])
lic = narrow["license"]
check("license version -> v2", lic["current_version"] == 2)
v2frags = {f["fragment_id"]: f for f in lic["versions"][-1]["fragments"]}
check("LOC withdrawn", v2frags["FRAG-LOC-01"]["status"] == "withdrawn" and v2frags["FRAG-LOC-01"]["withdrawn_by"] == "孙救火")
check("NAME withdrawn", v2frags["FRAG-NAME-01"]["status"] == "withdrawn")
check("CONC retained authorized", v2frags["FRAG-CONC-01"]["status"] == "authorized")
sr = narrow["scope_review"]
check("scope review created", sr and sr["id"].startswith("SCOPE-REV-") and sr["status"] == "复核中" and sr["to_version"] == 2,
      str(sr)[:200])
affected_nos = {(u["receipt_no"], u["version_no"]) for u in narrow["affected_usage"]}
check("affected includes queued old receipt v1", (OLD, 1) in affected_nos, str(affected_nos))
check("affected includes historical approved receipt", (HIST, 1) in affected_nos, str(affected_nos))

# 5. 片段使用核对
usage = jget("/api/citation/fragments/FRAG-LOC-01/usage")
check("usage lists drafts using location fragment", usage["usage_count"] >= 2,
      f"count={usage['usage_count']}")
hist_usage = next(u for u in usage["usage"] if u["receipt_no"] == HIST)
check("historical usage carries original approval scope",
      hist_usage["approved_by"] == "沈国审" and hist_usage["approved_scope"]["license_version"] == 1)

# 6. 撤回后受控入口只剩匿名结论
fr2 = jget(f"/api/citation/cases/{canon['case_id']}/fragments")
check("controlled entry after narrowing only authorized",
      [f["fragment_id"] for f in fr2["fragments"]] == ["FRAG-CONC-01"],
      str([f["fragment_id"] for f in fr2["fragments"]]))
st, claim_wd = call("POST", "/api/citation/claims", {
    "editor": "林晓宣", "fragment_ids": ["FRAG-LOC-01"]})
check("claim withdrawn fragment rejected", claim_wd.get("ok") is False and claim_wd.get("code") == "FRAGMENT_WITHDRAWN",
      str(claim_wd)[:200])

# 7. 原审核员先尝试批准旧稿 v1（含待批图文 ITM-01）→ 闸门拦截
st, appr = call("POST", f"/api/citation/receipts/{OLD}/approve", {
    "actor": "沈国审", "version_no": 1, "decision": "approve",
    "comment": "正要批准其中已有图文，按实际锁定版本办理"})
check("first approve attempt blocked", appr.get("ok") is False and appr.get("code") == "APPROVAL_GATE_BLOCKED",
      str(appr)[:300])
blocked_keys = {m["item_key"] for m in appr["gate"] if not m["publishable"]}
check("blocked items are ITM-01(image-text loc) and ITM-02(name)",
      blocked_keys == {"ITM-01", "ITM-02"}, str(blocked_keys))
pub_keys = {m["item_key"] for m in appr["gate"] if m["publishable"]}
check("ITM-03 anonymous conclusion still publishable", pub_keys == {"ITM-03"}, str(pub_keys))
codes = {f["code"] for m in appr["gate"] for f in m["findings"]}
check("gate cites license_withdrawn", "license_withdrawn" in codes, str(codes))
check("gate cites privacy token 东坡村三组/周某", {"privacy_token", "privacy_identifying_fragment"} & codes, str(codes))
check("attempt recorded on locked v1",
      appr["receipt"]["versions"][0]["attempts"][0]["result"] == "blocked"
      and appr["receipt"]["versions"][0]["attempts"][0]["basis"]["locked_version"] == 1)

# 8. 非原审核员不能批准
st, badrev = call("POST", f"/api/citation/receipts/{OLD}/approve",
                   {"actor": "别的审核员", "version_no": 1}, expect_status=403)
check("non-original reviewer forbidden", badrev.get("code") == "NOT_ORIGINAL_REVIEWER", str(badrev)[:200])

# 9. 从凭条重新打开表单
reopen = jget(f"/api/citation/receipts/{OLD}/reopen?version_no=1")
check("reopen form returns prefilled items", len(reopen["form"]["items"]) == 3)
sug = reopen["suggested_anonymous_item"]
check("reopen suggests anonymous-only paragraph",
      sug and sug["fragment_refs"] == ["FRAG-CONC-01"] and "周某" not in sug["text"] and "东坡村" not in sug["text"])

# 10. 继续递交只含匿名结论的一段 → v2
st, v2 = call("POST", f"/api/citation/receipts/{OLD}/versions", {
    "editor": "林晓宣",
    "note": "按更正后许可换版：仅保留匿名结论段",
    "items": [{"content_type": "text", "title": "复议案例匿名结论",
               "text": sug["text"], "fragment_refs": ["FRAG-CONC-01"],
               "citation_text": sug["text"]}],
})
check("anonymous-only v2 submitted", v2.get("ok") is True, str(v2)[:300])
check("receipt current version = 2", v2["receipt"]["current_version"] == 2)
rdy = v2["readiness"]
check("v2 all materials publishable", rdy["blocked_count"] == 0 and rdy["publishable_count"] == 1,
      str((rdy["publishable_count"], rdy["blocked_count"])))
check("v2 can approve", rdy["can_approve"] is True)
signers = [(s["name"], s["action"]) for s in rdy["signoff_requirements"]]
check("re-signer is original reviewer 沈国审", any(n == "沈国审" for n, _ in signers), str(signers))
check("v2 locked to license v2", rdy["locked_license_version"] == 2 and rdy["current_license_version"] == 2)

# 11. 核对 readiness 端点（独立调用）
rdy2 = jget(f"/api/citation/receipts/{OLD}/readiness?version_no=2")["readiness"]
check("readiness endpoint consistent", rdy2["can_approve"] is True and rdy2["signoff_requirements"])

# 12. 原审核员批准 v2
st, appr2 = call("POST", f"/api/citation/receipts/{OLD}/approve", {
    "actor": "沈国审", "version_no": 2, "decision": "approve",
    "comment": "新版仅含匿名结论，与现行许可 v2 一致，重新签认"})
check("v2 approved by original reviewer", appr2.get("ok") is True, str(appr2)[:300])
apr_scope = appr2["approval"]["approved_scope"]
check("v2 approval scope only anonymous fragment",
      apr_scope["fragment_ids"] == ["FRAG-CONC-01"] and apr_scope["license_version"] == 2,
      str(apr_scope))
check("receipt status 已批准", appr2["receipt"]["status"] == "已批准")

# 13. 原审核员回查：历次送审与当时批准范围
arch = jget("/api/citation/reviewer-archive/沈国审")
nos = {i["receipt_no"]: i for i in arch["items"]}
check("archive contains both receipts", OLD in nos and HIST in nos, str(list(nos)))
hist_v1 = nos[HIST]["versions"][0]
check("history approval scope preserved (license v1, 3 fragments)",
      hist_v1["approvals"][0]["approved_scope"]["license_version"] == 1
      and set(hist_v1["approvals"][0]["approved_scope"]["fragment_ids"]) ==
      {"FRAG-LOC-01", "FRAG-NAME-01", "FRAG-CONC-01"})
old_versions = nos[OLD]["versions"]
check("old receipt keeps v1 blocked attempt and v2 approval",
      old_versions[0]["attempts"] and old_versions[0]["attempts"][0]["result"] == "blocked"
      and old_versions[1]["approvals"] and old_versions[1]["approvals"][0]["decision"] == "approved")

# 14. 已送审内容可回查（receipt detail + events）
detail = jget(f"/api/citation/receipts/{OLD}")
check("receipt detail has 2 versions", len(detail["receipt"]["versions"]) == 2)
check("receipt audit events present", len(detail["audit_events"]) >= 3, str(len(detail["audit_events"])))

# 15. 新鲜全流程（reset 后由脚本从零走一遍编辑送审→承办收窄→拦截→换版→批准）
call("POST", "/api/citation/reset", {"confirm": True})
claim = call("POST", "/api/citation/claims", {
    "editor": "林晓宣", "campaign_id": 3,
    "fragment_ids": ["FRAG-LOC-01", "FRAG-NAME-01", "FRAG-CONC-01"],
    "purpose": "脚本全流程"})[1]
check("fresh claim ok", claim.get("ok") and len(claim["claim"]["fragments"]) == 3)
conc_text = next(f["text"] for f in jget("/api/citation/cases/CITE-CASE-2026-001/fragments")["fragments"]
                 if f["fragment_id"] == "FRAG-CONC-01")
draft = call("POST", "/api/citation/receipts", {
    "title": "脚本全流程旧稿", "editor": "林晓宣", "reviewer": "沈国审",
    "campaign_id": 3, "claim_id": claim["claim"]["id"],
    "items": [
        {"item_key": "X1", "content_type": "image_text", "title": "现场图文",
         "text": "松岭林区东坡村三组焚烧秸秆现场", "fragment_refs": ["FRAG-LOC-01"]},
        {"item_key": "X2", "content_type": "text", "title": "姓名段",
         "text": "当事人村民周某", "fragment_refs": ["FRAG-NAME-01"]},
        {"item_key": "X3", "content_type": "text", "title": "结论",
         "text": conc_text, "fragment_refs": ["FRAG-CONC-01"]},
    ]})[1]
check("fresh draft submitted", draft.get("ok"), str(draft)[:300])
R = draft["receipt"]["receipt_no"]
check("fresh receipt number issued", R.startswith("SX-") and R != OLD, R)
n2 = call("POST", "/api/citation/licenses/LIC-CITE-001/narrow", {
    "actor": "孙救火", "reason": "复议待查，缩小范围",
    "withdraw_fragment_ids": ["FRAG-LOC-01", "FRAG-NAME-01"],
    "retain_fragment_ids": ["FRAG-CONC-01"]})[1]
check("fresh narrow ok", n2.get("ok"))
bl = call("POST", f"/api/citation/receipts/{R}/approve",
          {"actor": "沈国审", "version_no": 1})[1]
check("fresh v1 approval blocked", bl.get("ok") is False and bl["code"] == "APPROVAL_GATE_BLOCKED")
an = jget(f"/api/citation/receipts/{R}/reopen")["suggested_anonymous_item"]["text"]
v2f = call("POST", f"/api/citation/receipts/{R}/versions", {
    "editor": "林晓宣",
    "items": [{"content_type": "text", "title": "匿名结论", "text": an,
               "fragment_refs": ["FRAG-CONC-01"]}]})[1]
check("fresh v2 submitted", v2f.get("ok") and v2f["readiness"]["can_approve"])
ap = call("POST", f"/api/citation/receipts/{R}/approve",
          {"actor": "沈国审", "version_no": 2})[1]
check("fresh v2 approved", ap.get("ok") and ap["receipt"]["status"] == "已批准", str(ap)[:200])

# 16. 隐私兜底：即使只引用匿名片段，正文夹带姓名/定位也会在批准时拦截
bad = call("POST", f"/api/citation/receipts/{R}/versions", {
    "editor": "林晓宣",
    "items": [{"content_type": "text", "title": "夹带",
               "text": an + " 当事人周某就住在东坡村三组。",
               "fragment_refs": ["FRAG-CONC-01"]}]})[1]
check("privacy-leak version accepted into queue (gate recorded)", bad.get("ok") is True)
vn = bad["receipt"]["current_version"]
leak_appr = call("POST", f"/api/citation/receipts/{R}/approve",
                 {"actor": "沈国审", "version_no": vn})[1]
check("approval of privacy-leak version blocked",
      leak_appr.get("ok") is False and leak_appr.get("code") == "APPROVAL_GATE_BLOCKED",
      str(leak_appr)[:200])

print(f"\n==== {len(PASS)} passed, {len(FAIL)} failed ====")
if FAIL:
    print("FAILED:", FAIL)
    sys.exit(1)
print("ALL SCENARIO ASSERTIONS PASSED")
