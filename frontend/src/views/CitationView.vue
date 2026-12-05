<template>
  <section class="page citation-page" data-testid="citation-view">
    <header class="page-head">
      <div>
        <h2>案例引用审批</h2>
        <p class="page-desc">
          宣传行动从违规记录的复议案例中受控领用片段：承办人或获明确委托的复核人发出可引用许可，
          稿件送审逐段核对授权；许可更正后撤回片段拦截旧稿，凭条可重开续报匿名结论，
          原审核员重新签认，已送审内容与当时批准范围全程可回查。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="reset-scenario" type="button" :disabled="busy" @click="resetScenario">
          重置演练数据
        </button>
      </div>
    </header>

    <!-- 操作身份切换（系统无登录，以姓名作为授权核验身份） -->
    <div class="cit-role-bar" data-testid="role-bar">
      <span class="cit-role-label">当前身份：</span>
      <button
        v-for="r in roles"
        :key="r.key"
        type="button"
        class="btn cit-role-btn"
        :class="{ primary: actor.trim() === r.name }"
        :data-testid="`role-${r.key}`"
        @click="switchRole(r)"
      >
        {{ r.label }}<small>{{ r.name }}</small>
      </button>
      <input
        v-model="actor"
        class="cit-actor-input"
        data-testid="actor-name"
        placeholder="输入操作人姓名"
        aria-label="操作人姓名"
      />
      <span class="cit-role-hint" data-testid="role-hint">{{ roleHint }}</span>
    </div>

    <p v-if="message" class="cit-message" :class="messageKind" data-testid="citation-message">
      {{ message }}
    </p>

    <!-- 剧情步骤指引 -->
    <ol class="cit-steps" data-testid="story-steps">
      <li v-for="s in storySteps" :key="s.step" :class="{ done: s.done, active: !s.done && isFirstPending(s.step) }">
        <button type="button" class="cit-step" :data-testid="`story-step-${s.step}`" @click="goStep(s)">
          <span class="cit-step-no">{{ s.done ? '✓' : s.step }}</span>
          <span class="cit-step-label">{{ s.label }}</span>
        </button>
      </li>
    </ol>

    <nav class="cit-tabs">
      <button
        v-for="t in tabs"
        :key="t.key"
        type="button"
        class="cit-tab"
        :class="{ active: tab === t.key }"
        :data-testid="`tab-${t.key}`"
        @click="tab = t.key"
      >
        {{ t.label }}
      </button>
    </nav>

    <!-- ============ 1. 受控案例入口 ============ -->
    <div v-if="tab === 'catalog'" class="cit-panel">
      <div class="cit-grid-2">
        <article class="cit-card">
          <h3>违规档案案例 · {{ scenario?.case.title ?? CASE_ID }}</h3>
          <dl class="cit-dl">
            <dt>关联违规档案</dt><dd>{{ scenario?.case.violate_ref }}（{{ scenario?.case.violation_behavior }}）</dd>
            <dt>档案承办人</dt><dd>{{ scenario?.case.handler_name }}（{{ scenario?.case.handler_title }}）</dd>
            <dt>复议状态</dt>
            <dd>
              <span class="cit-pill" :class="scenario?.case.reconsider_info_pending ? 'warn' : 'ok'">
                {{ scenario?.case.reconsideration_status }}
              </span>
              <span v-if="scenario?.case.reconsider_info_pending" class="cit-warn-text">复议信息仍待查</span>
            </dd>
            <dt>隐私规则</dt><dd class="cit-rule-text">{{ scenario?.case.privacy_rule }}</dd>
            <dt>明确委托复核人</dt>
            <dd>
              <span v-for="e in scenario?.case.entrustments ?? []" :key="e.id" class="cit-entrust">
                {{ e.reviewer_name }}（{{ e.role }}，{{ e.granted_by }} 于 {{ e.granted_at }} 委托：{{ e.scope }}）
              </span>
            </dd>
          </dl>
          <div class="cit-license-box">
            <div class="cit-license-head">
              <strong>可引用许可 {{ scenario?.license.id }}</strong>
              <span class="cit-pill ok">当前 v{{ scenario?.license.current_version }}</span>
            </div>
            <p>签发人：{{ scenario?.license.issued_by }} ｜ 更新：{{ scenario?.license.updated_at }}</p>
            <p v-for="v in scenario?.license.versions ?? []" :key="v.version" class="cit-license-line">
              v{{ v.version }}（{{ v.issued_at }} · {{ v.issued_by }}）：{{ v.scope_summary }}
            </p>
          </div>
          <p class="cit-entry-rule" data-testid="entry-rule">{{ fragmentsResp?.rule }}</p>
        </article>

        <article class="cit-card">
          <h3>受控片段目录 <small>宣传人员只看到承办授权公开的片段</small></h3>
          <div class="cit-frag-list">
            <div
              v-for="f in fragments"
              :key="f.fragment_id"
              class="cit-frag"
              :data-testid="`fragment-card-${f.fragment_id}`"
            >
              <div class="cit-frag-head">
                <span class="cit-kind" :class="kindClass(f.kind)">{{ kindLabel(f.kind) }}</span>
                <strong>{{ f.title }}</strong>
                <label class="cit-pick">
                  <input v-model="selectedFrags" type="checkbox" :value="f.fragment_id" />
                  勾选
                </label>
              </div>
              <p class="cit-frag-text">{{ f.text }}</p>
              <div class="cit-frag-meta">
                {{ f.fragment_id }} ｜ 许可 v{{ fragmentsResp?.license.version }} ｜ 授权人 {{ fragmentsResp?.license.issued_by }}
                <span v-if="f.anonymized" class="cit-pill ok">已匿名</span>
              </div>
              <button
                type="button"
                class="btn primary cit-small"
                :data-testid="`claim-${f.fragment_id}`"
                :disabled="busy"
                @click="claimOne(f.fragment_id)"
              >
                领用此片段
              </button>
            </div>
            <p v-if="!fragments.length" class="cit-empty">当前许可没有可领用的授权片段（可能已被承办全部收回）。</p>
          </div>
          <div class="cit-actions">
            <button
              type="button"
              class="btn primary"
              data-testid="claim-selected"
              :disabled="busy || !selectedFrags.length"
              @click="claimSelected"
            >
              领用所选片段（{{ selectedFrags.length }}）
            </button>
            <button type="button" class="btn" data-testid="go-new-draft-from-catalog" @click="openCreate">
              领用后新建送审
            </button>
          </div>
        </article>
      </div>

      <article class="cit-card">
        <h3>领用记录（受控入口凭证）</h3>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr><th>领用凭证</th><th>编辑</th><th>许可版本</th><th>片段</th><th>用途</th><th>关联凭条</th><th>状态</th></tr>
            </thead>
            <tbody>
              <tr v-for="c in claims" :key="c.id" :data-testid="`claim-row-${c.id}`">
                <td>{{ c.id }}</td>
                <td>{{ c.editor }}</td>
                <td>{{ c.license_id }} v{{ c.license_version }}</td>
                <td>{{ c.fragment_ids.join('、') }}</td>
                <td>{{ c.purpose || '—' }}</td>
                <td>{{ c.receipt_no || '—' }}</td>
                <td>{{ c.status }}</td>
              </tr>
              <tr v-if="!claims.length"><td colspan="7" class="empty-state">暂无领用记录</td></tr>
            </tbody>
          </table>
        </div>
      </article>
    </div>

    <!-- ============ 2. 送审凭条 ============ -->
    <div v-if="tab === 'receipts'" class="cit-panel">
      <div class="cit-receipt-layout">
        <aside class="cit-card cit-receipt-list">
          <div class="cit-list-head">
            <h3>宣传送审凭条</h3>
            <button type="button" class="btn primary cit-small" data-testid="new-draft" @click="openCreate">新建送审</button>
          </div>
          <button
            v-for="r in receipts"
            :key="r.receipt_no"
            type="button"
            class="cit-receipt-item"
            :class="{ selected: selectedNo === r.receipt_no }"
            :data-testid="`receipt-row-${r.receipt_no}`"
            @click="selectReceipt(r.receipt_no)"
          >
            <div class="cit-ri-top">
              <strong>{{ r.receipt_no }}</strong>
              <span class="cit-pill" :class="statusClass(r.status)">{{ r.status }}</span>
            </div>
            <div class="cit-ri-title">{{ r.title }}</div>
            <div class="cit-ri-meta">{{ r.editor }} 编辑 ｜ 原审核员 {{ r.reviewer }} ｜ v{{ r.current_version }} ｜ {{ r.item_count }} 段</div>
          </button>
          <p v-if="!receipts.length" class="cit-empty">暂无送审凭条。</p>
        </aside>

        <section class="cit-card cit-receipt-detail" data-testid="receipt-detail">
          <div v-if="!detail" class="cit-empty">
            选择左侧凭条，查看锁定的审核版本、逐段授权核对、批准尝试与签认范围。
          </div>
          <template v-else>
            <div class="cit-detail-head">
              <div>
                <h3 data-testid="detail-title">{{ detail.title }}</h3>
                <div class="cit-detail-meta">
                  <span class="cit-receipt-no" data-testid="detail-no">{{ detail.receipt_no }}</span>
                  <span class="cit-pill" :class="statusClass(detail.status)">{{ detail.status }}</span>
                  <span v-if="detail.published" class="cit-pill ok">已发布</span>
                </div>
                <div class="cit-detail-meta">
                  宣传活动：{{ detail.campaign_title || ('#' + detail.campaign_id) || '—' }}
                  ｜ 编辑 {{ detail.editor }} ｜ 原审核员 {{ detail.reviewer }} ｜ 建立于 {{ detail.created_at }}
                </div>
              </div>
              <div class="cit-detail-actions">
                <button type="button" class="btn" data-testid="check-readiness" :disabled="busy" @click="checkReadiness">
                  核对可发布材料 / 重新签认
                </button>
                <button type="button" class="btn primary" data-testid="reopen" :disabled="busy" @click="openResubmit">
                  从凭条重新打开表单
                </button>
              </div>
            </div>

            <div class="cit-version-tabs" data-testid="version-tabs">
              <button
                v-for="v in detail.versions"
                :key="v.version_no"
                type="button"
                class="cit-version-tab"
                :class="{ active: selectedVersion === v.version_no }"
                :data-testid="`version-tab-${v.version_no}`"
                @click="selectVersion(v.version_no)"
              >
                v{{ v.version_no }} · {{ v.status }}
              </button>
            </div>

            <div
              v-if="currentReadiness"
              class="cit-gate"
              :class="currentReadiness.blocked_count ? 'blocked' : 'ok'"
              data-testid="readiness-panel"
            >
              <div class="cit-gate-summary">
                <strong>
                  按当前许可核对 v{{ currentReadiness.version_no }}：
                  可发布 {{ currentReadiness.publishable_count }} 段 ｜ 拦截 {{ currentReadiness.blocked_count }} 段
                </strong>
                <span>锁定许可 v{{ currentReadiness.locked_license_version }} → 当前许可 v{{ currentReadiness.current_license_version }}</span>
              </div>
              <ul v-if="currentReadiness.signoff_requirements.length" class="cit-signoff" data-testid="signoff-list">
                <li v-for="(s, i) in currentReadiness.signoff_requirements" :key="i" :data-testid="`signoff-${i}`">
                  <span class="cit-signoff-tag">需要重新签认</span>
                  <strong>{{ s.name }}（{{ s.role }}）</strong>：{{ s.action }}。{{ s.reason }}
                </li>
              </ul>
              <p class="cit-guidance">{{ currentReadiness.guidance }}</p>
            </div>

            <div class="cit-materials">
              <article
                v-for="item in activeVersion?.items ?? []"
                :key="item.item_key || item.text"
                class="cit-material"
                :class="{ blocked: materialFor(item.item_key) && !materialFor(item.item_key)!.publishable }"
                :data-testid="`material-${item.item_key}`"
              >
                <div class="cit-material-head">
                  <span class="cit-kind" :class="item.content_type === 'image_text' ? 'kind-image' : 'kind-text'">
                    {{ item.content_type === 'image_text' ? '已有图文' : '文字段' }}
                  </span>
                  <strong>{{ item.title || item.item_key }}</strong>
                  <span
                    v-if="materialFor(item.item_key)"
                    class="cit-pill"
                    :class="materialFor(item.item_key)!.publishable ? 'ok' : 'no'"
                    :data-testid="`material-state-${item.item_key}`"
                  >
                    {{ materialFor(item.item_key)!.publishable ? '仍可发布' : '不可发布' }}
                  </span>
                </div>
                <p class="cit-item-text">{{ item.text }}</p>
                <p v-if="item.content_type === 'image_text'" class="cit-image-desc">
                  🖼 配图说明：{{ item.image_desc || item.image_placeholder || '（无）' }}
                </p>
                <div class="cit-item-refs">
                  <span v-for="fid in item.fragment_refs" :key="fid" class="cit-ref" :data-testid="`item-ref-${fid}`">
                    引用 {{ fid }}
                    <em v-if="fragmentStatus(fid)" :class="fragmentStatus(fid) === 'authorized' ? 'st-ok' : 'st-no'">
                      （{{ fragmentStatus(fid) === 'authorized' ? '当前授权' : '已收回' }}）
                    </em>
                  </span>
                </div>
                <ul v-if="materialFor(item.item_key)?.findings?.length" class="cit-findings">
                  <li v-for="(f, i) in materialFor(item.item_key)!.findings" :key="i" :data-testid="`finding-${item.item_key}-${i}`">
                    ⚠ {{ f.message }}
                  </li>
                </ul>
              </article>
            </div>

            <div v-if="activeVersion?.attempts?.length" class="cit-records">
              <h4>批准尝试记录（以实际锁定版本为依据）</h4>
              <div v-for="a in activeVersion.attempts" :key="a.id" class="cit-attempt" :data-testid="`attempt-${a.id}`">
                <strong>{{ a.id }}</strong> ｜ {{ a.at }} ｜ {{ a.actor }} 对 v{{ a.version_no }} 办理「{{ a.decision === 'approve' ? '批准' : '退回' }}」
                → <span :class="a.result === 'blocked' ? 'cit-no-text' : 'cit-ok-text'">{{ attemptResultLabel(a.result) }}</span>
                <span v-if="a.blocked_item_keys?.length">；拦截材料：{{ a.blocked_item_keys.join('、') }}</span>
              </div>
            </div>

            <div v-if="activeVersion?.approvals?.length" class="cit-records">
              <h4>签认与当时批准范围</h4>
              <div v-for="a in activeVersion.approvals" :key="a.id" class="cit-approval" :data-testid="`approval-${a.id}`">
                <strong>{{ a.id }}</strong> ｜ {{ a.at }} ｜ {{ a.actor }} 批准 v{{ a.version_no }}
                <p v-if="a.comment">意见：{{ a.comment }}</p>
                <div v-if="a.approved_scope" class="cit-scope-box" data-testid="approved-scope">
                  <div>批准范围：许可 {{ a.approved_scope.license_id }} v{{ a.approved_scope.license_version }}；
                    材料 {{ a.approved_scope.item_keys.join('、') }}；片段 {{ a.approved_scope.fragment_ids.join('、') }}</div>
                  <div>{{ a.approved_scope.scope_summary }}</div>
                </div>
              </div>
            </div>

            <div class="cit-approve-bar" data-testid="approve-bar">
              <button
                type="button"
                class="btn primary"
                :data-testid="`approve-${detail.receipt_no}-v${selectedVersion}`"
                :disabled="busy || actor.trim() !== detail.reviewer || activeVersion?.status === '已批准'"
                @click="attemptApprove('approve')"
              >
                原审核员尝试批准 v{{ selectedVersion }}
              </button>
              <button
                type="button"
                class="btn"
                :data-testid="`return-${detail.receipt_no}-v${selectedVersion}`"
                :disabled="busy || actor.trim() !== detail.reviewer"
                @click="attemptApprove('return')"
              >
                退回补正
              </button>
              <span v-if="actor.trim() !== detail.reviewer" class="cit-warn-text">
                当前身份「{{ actor || '空' }}」不是该凭条原审核员「{{ detail.reviewer }}」，请切换到「原审核员」身份后办理。
              </span>
              <span v-else-if="activeVersion?.status === '已批准'" class="cit-ok-text">该版本已批准，批准范围已留档。</span>
            </div>

            <div v-if="approveResult && approveResult.ok === false" class="cit-result-block blocked" data-testid="approve-result-blocked">
              <h4>批准未通过：撤回片段不能随已排队旧稿发布</h4>
              <p>{{ approveResult.message }}</p>
              <button type="button" class="btn primary" data-testid="blocked-reopen" @click="openResubmit">
                从宣传送审凭条重新打开表单，只递交匿名结论段
              </button>
            </div>
          </template>
        </section>
      </div>
    </div>

    <!-- ============ 3. 许可与范围复核 ============ -->
    <div v-if="tab === 'license'" class="cit-panel">
      <div class="cit-grid-2">
        <article class="cit-card">
          <h3>违规档案发出的可引用许可（版本留痕）</h3>
          <div
            v-for="v in scenario?.license.versions ?? []"
            :key="v.version"
            class="cit-license-version"
            :class="{ current: v.version === scenario?.license.current_version }"
            :data-testid="`license-version-${v.version}`"
          >
            <div class="cit-lv-head">
              <strong>v{{ v.version }}</strong>
              <span class="cit-pill" :class="v.change === 'narrow_scope' ? 'warn' : 'ok'">
                {{ v.change === 'narrow_scope' ? '缩小准用范围更正' : '首次签发' }}
              </span>
              <span>{{ v.issued_by }} ｜ {{ v.issued_at }}</span>
            </div>
            <p v-if="v.note" class="cit-muted">事由：{{ v.note }}</p>
            <p class="cit-scope-summary">{{ v.scope_summary }}</p>
            <div v-for="f in v.fragments" :key="f.fragment_id" class="cit-frag-mini" :data-testid="`license-frag-${f.fragment_id}-v${v.version}`">
              <span class="cit-kind" :class="kindClass(f.kind)">{{ kindLabel(f.kind) }}</span>
              <code>{{ f.fragment_id }}</code>
              <span>{{ f.title }}</span>
              <span class="cit-pill" :class="f.status === 'authorized' ? 'ok' : 'no'">
                {{ f.status === 'authorized' ? '授权可引用' : '已收回' }}
              </span>
              <div v-if="f.withdraw_reason" class="cit-withdraw-reason">
                收回原因：{{ f.withdraw_reason }}（{{ f.withdrawn_by }} 于 {{ f.withdrawn_at }}）
              </div>
            </div>
          </div>
        </article>

        <article class="cit-card">
          <h3>承办提交缩小准用范围的请求</h3>
          <p class="cit-muted">
            可办理人：本案承办人「{{ scenario?.case.handler_name }}」或获明确委托的复核人
            「{{ scenario?.case.entrustments?.[0]?.reviewer_name }}」；其他身份提交会被拒绝（403）。
          </p>
          <div v-for="f in currentLicenseFragments" :key="f.fragment_id" class="cit-narrow-row" :data-testid="`narrow-row-${f.fragment_id}`">
            <span class="cit-narrow-frag">
              <span class="cit-kind" :class="kindClass(f.kind)">{{ kindLabel(f.kind) }}</span>
              <code>{{ f.fragment_id }}</code> {{ f.title }}
            </span>
            <span class="cit-radios">
              <label><input v-model="narrowDecisions[f.fragment_id]" type="radio" value="withdrawn" :data-testid="`narrow-withdraw-${f.fragment_id}`" /> 收回</label>
              <label><input v-model="narrowDecisions[f.fragment_id]" type="radio" value="authorized" :data-testid="`narrow-retain-${f.fragment_id}`" /> 保留授权</label>
            </span>
          </div>
          <label class="cit-field">
            <span>更正 / 缩小范围原因</span>
            <textarea v-model="narrowReason" rows="3" data-testid="narrow-reason"></textarea>
          </label>
          <div class="cit-actions">
            <button type="button" class="btn primary" data-testid="narrow-submit" :disabled="busy" @click="submitNarrow">
              提交缩小范围请求并更正许可
            </button>
          </div>
          <div v-if="narrowResult" class="cit-result-block" :class="narrowResult.ok ? 'ok' : 'blocked'" data-testid="narrow-result">
            <p><strong>{{ narrowResult.message }}</strong></p>
            <template v-if="narrowResult.scope_review">
              <p>范围复核单：{{ narrowResult.scope_review.id }}（{{ narrowResult.scope_review.status }}），
                核对到 {{ narrowResult.scope_review.affected_count }} 处在用材料。</p>
              <ul>
                <li v-for="u in narrowResult.affected_usage ?? []" :key="`${u.receipt_no}-${u.version_no}-${u.item_key}`">
                  {{ u.receipt_no }} v{{ u.version_no }} · {{ u.item_key }}（{{ u.item_title }}）· {{ u.version_status }} · 审核员 {{ u.reviewer }}
                </li>
              </ul>
            </template>
          </div>
        </article>
      </div>

      <article class="cit-card">
        <h3>复议承办核对：哪些稿件还在用该片段</h3>
        <div class="cit-usage-btns">
          <button
            v-for="f in currentLicenseFragments"
            :key="f.fragment_id"
            type="button"
            class="btn cit-small"
            :data-testid="`usage-btn-${f.fragment_id}`"
            @click="loadUsage(f.fragment_id)"
          >
            核对 {{ f.fragment_id }}
          </button>
        </div>
        <div v-if="usage" class="cit-usage-panel" :data-testid="`usage-panel-${usage.fragment?.fragment_id}`">
          <p>
            片段 <code>{{ usage.fragment?.fragment_id }}</code>（{{ usage.fragment?.title }}）
            当前状态：
            <span class="cit-pill" :class="usage.fragment?.status === 'authorized' ? 'ok' : 'no'">
              {{ usage.fragment?.status === 'authorized' ? '授权中' : '已收回' }}
            </span>
            ｜ 在用材料 {{ usage.usage_count }} 处（排队 {{ usage.queued_count }}，已批准 {{ usage.approved_count }}）
          </p>
          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr><th>送审凭条</th><th>稿件</th><th>版本/材料</th><th>编辑</th><th>原审核员</th><th>版本状态</th><th>当时批准范围</th></tr>
              </thead>
              <tbody>
                <tr v-for="u in usage.usage" :key="`${u.receipt_no}-${u.version_no}-${u.item_key}`" :data-testid="`usage-row-${u.receipt_no}-${u.item_key}`">
                  <td>{{ u.receipt_no }}</td>
                  <td>{{ u.title }}</td>
                  <td>v{{ u.version_no }} · {{ u.item_key }}（{{ u.item_title }}）</td>
                  <td>{{ u.editor }}</td>
                  <td>{{ u.reviewer }}</td>
                  <td>{{ u.version_status }}{{ u.published ? ' / 已发布' : '' }}</td>
                  <td>
                    <span v-if="u.approved_scope">已由 {{ u.approved_by }} 按许可 v{{ u.approved_scope.license_version }} 批准（{{ u.approved_at }}）</span>
                    <span v-else class="cit-muted">尚未批准</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </article>

      <article class="cit-card">
        <h3>范围复核单</h3>
        <div v-for="r in reviews" :key="r.id" class="cit-review" :data-testid="`review-${r.id}`">
          <div class="cit-lv-head">
            <strong>{{ r.id }}</strong>
            <span class="cit-pill" :class="r.status === '已复核' ? 'ok' : 'warn'">{{ r.status }}</span>
            <span>{{ r.requested_by }} 于 {{ r.requested_at }} 发起</span>
            <span v-if="r.to_version">许可 v{{ r.from_version }} → v{{ r.to_version }}</span>
          </div>
          <p>事由：{{ r.reason }}</p>
          <p>受影响稿件 {{ r.affected_count }} 处：
            <span v-for="a in r.affected_receipts" :key="`${a.receipt_no}-${a.item_key}`" class="cit-ref">
              {{ a.receipt_no }} v{{ a.version_no }} {{ a.item_key }}（{{ a.version_status }}）
            </span>
          </p>
          <div v-if="r.resolution" class="cit-scope-box">
            复核结论（{{ r.resolution.resolved_by }} @ {{ r.resolution.resolved_at }}）：{{ r.resolution.conclusion }}
          </div>
          <div v-else class="cit-actions">
            <input
              v-model="resolveInputs[r.id]"
              class="cit-resolve-input"
              :data-testid="`resolve-input-${r.id}`"
              placeholder="填写范围复核结论（承办人/委托复核人）"
            />
            <button type="button" class="btn primary cit-small" :data-testid="`resolve-review-${r.id}`" @click="resolveReview(r.id)">
              办结范围复核
            </button>
          </div>
        </div>
        <p v-if="!reviews.length" class="cit-empty">尚未发起范围复核；在上方提交缩小范围请求后会自动生成。</p>
      </article>
    </div>

    <!-- ============ 4. 原审核员回查 ============ -->
    <div v-if="tab === 'archive'" class="cit-panel">
      <article class="cit-card">
        <div class="cit-list-head">
          <h3>原审核人员查验档案</h3>
          <div class="cit-archive-query">
            <input v-model="archiveReviewer" data-testid="archive-reviewer-input" placeholder="审核员姓名" />
            <button type="button" class="btn primary" data-testid="archive-query" :disabled="busy" @click="loadArchive">查验</button>
          </div>
        </div>
        <p class="cit-muted">已经送审过的稿件、锁定审核版本和当时的批准范围，由指定的原审核人员在此查验；其他身份仅能看到当前流程信息。</p>
        <div v-for="item in archive?.items ?? []" :key="item.receipt_no" class="cit-archive-receipt" :data-testid="`archive-item-${item.receipt_no}`">
          <h4>
            {{ item.receipt_no }} · {{ item.title }}
            <span class="cit-pill" :class="statusClass(item.status)">{{ item.status }}</span>
          </h4>
          <p class="cit-muted">编辑 {{ item.editor }} ｜ 建立 {{ item.created_at }} ｜ 当前 v{{ item.current_version }}</p>
          <div v-for="v in item.versions" :key="v.version_no" class="cit-archive-version" :data-testid="`archive-version-${item.receipt_no}-v${v.version_no}`">
            <div class="cit-av-head">
              <strong>v{{ v.version_no }}</strong>
              <span class="cit-pill" :class="statusClass(v.status)">{{ v.status }}</span>
              <span>提交 {{ v.submitted_at }} ｜ {{ v.submitted_by }} ｜ 锁定许可 v{{ v.license_version }}</span>
            </div>
            <details class="cit-arch-items">
              <summary>查看锁定稿件内容（{{ v.items.length }} 段，含图文）</summary>
              <div v-for="it in v.items" :key="it.item_key" class="cit-arch-item" :data-testid="`archive-item-material-${it.item_key}`">
                <span class="cit-kind" :class="it.content_type === 'image_text' ? 'kind-image' : 'kind-text'">
                  {{ it.content_type === 'image_text' ? '图文' : '文字' }}
                </span>
                <strong>{{ it.title }}</strong>：{{ it.text }}
                <span v-if="it.image_desc" class="cit-muted">（配图：{{ it.image_desc }}）</span>
                <em class="cit-ref">引用 {{ (it.fragment_refs ?? []).join('、') || '无' }}</em>
              </div>
            </details>
            <div v-for="a in v.approvals" :key="a.id" class="cit-approval" data-testid="archive-approval">
              <strong>当时签认 {{ a.id }}</strong> ｜ {{ a.at }} ｜ {{ a.actor }} ｜ {{ a.decision }}
              <div v-if="a.approved_scope" class="cit-scope-box">
                <div>批准范围依据：{{ a.approved_scope.license_id }} v{{ a.approved_scope.license_version }}
                  （锁定送审许可 v{{ a.approved_scope.locked_license_version ?? '—' }}）</div>
                <div>批准材料：{{ a.approved_scope.item_keys.join('、') }} ｜ 片段：{{ a.approved_scope.fragment_ids.join('、') }}</div>
                <div>{{ a.approved_scope.scope_summary }}</div>
              </div>
            </div>
            <div v-for="at in v.attempts" :key="at.id" class="cit-attempt">
              批准尝试 {{ at.id }} @ {{ at.at }}（{{ at.actor }}）：{{ attemptResultLabel(at.result) }}
              <span v-if="at.blocked_item_keys?.length">；拦截 {{ at.blocked_item_keys.join('、') }}</span>
            </div>
          </div>
        </div>
        <p v-if="archive && !archive.items.length" class="cit-empty">该审核员名下没有已送审稿件。</p>
      </article>
    </div>

    <!-- ============ 重新打开表单 / 递交新版本 弹窗 ============ -->
    <div v-if="resubmitOpen" class="modal-backdrop" data-testid="resubmit-modal" @click.self="resubmitOpen = false">
      <form class="modal cit-modal-wide" data-testid="resubmit-form" @submit.prevent="submitVersion">
        <h3>从送审凭条 {{ selectedNo }} 重新打开表单</h3>
        <p class="cit-muted">按凭条锁定版本预填；可一键替换为当前许可仍授权的匿名结论段，递交后生成新的审核版本。</p>
        <div class="cit-modal-toolbar">
          <button type="button" class="btn" data-testid="fill-anonymous" @click="fillAnonymous">
            填入匿名结论段（仅一段）
          </button>
          <button type="button" class="btn ghost" data-testid="add-resubmit-item" @click="addResubmitItem">新增一段</button>
        </div>
        <div v-for="(it, i) in resubmitItems" :key="i" class="cit-edit-item" :data-testid="`resubmit-item-${i}`">
          <div class="cit-edit-row">
            <label class="cit-field">
              <span>类型</span>
              <select v-model="it.content_type" :data-testid="`resubmit-type-${i}`">
                <option value="text">文字段</option>
                <option value="image_text">已有图文</option>
              </select>
            </label>
            <label class="cit-field grow">
              <span>小标题</span>
              <input v-model="it.title" :data-testid="`resubmit-title-${i}`" />
            </label>
            <label class="cit-field">
              <span>引用片段</span>
              <select v-model="it.fragment_id" :data-testid="`resubmit-fragment-${i}`">
                <option value="">不引用片段（自由稿）</option>
                <option v-for="f in reopenFragments" :key="f.fragment_id" :value="f.fragment_id">
                  {{ f.fragment_id }} · {{ f.title }}（{{ f.status === 'authorized' ? '授权' : '已收回' }}）
                </option>
              </select>
            </label>
          </div>
          <label class="cit-field">
            <span>正文 / 图注</span>
            <textarea v-model="it.text" rows="4" :data-testid="`resubmit-text-${i}`"></textarea>
          </label>
          <label v-if="it.content_type === 'image_text'" class="cit-field">
            <span>配图说明</span>
            <input v-model="it.image_desc" :data-testid="`resubmit-image-${i}`" />
          </label>
          <button type="button" class="link cit-remove" :data-testid="`resubmit-remove-${i}`" @click="resubmitItems.splice(i, 1)">移除该段</button>
        </div>
        <label class="cit-field">
          <span>版本说明</span>
          <input v-model="resubmitNote" data-testid="resubmit-note" placeholder="例如：按许可 v2 缩小范围，仅保留匿名结论" />
        </label>
        <div class="page-actions">
          <button type="button" class="btn" data-testid="resubmit-cancel" @click="resubmitOpen = false">取消</button>
          <button type="submit" class="btn primary" data-testid="submit-version" :disabled="busy || !resubmitItems.some((i) => i.text.trim())">
            {{ busy ? '递交中…' : '递交新版本送审' }}
          </button>
        </div>
      </form>
    </div>

    <!-- ============ 新建送审弹窗 ============ -->
    <div v-if="createOpen" class="modal-backdrop" data-testid="create-modal" @click.self="createOpen = false">
      <form class="modal cit-modal-wide" data-testid="create-form" @submit.prevent="submitCreate">
        <h3>宣传行动新建送审（读取当前可引用许可）</h3>
        <div class="cit-edit-row">
          <label class="cit-field grow">
            <span>稿件标题</span>
            <input v-model="createForm.title" data-testid="create-title" required />
          </label>
          <label class="cit-field">
            <span>原审核员</span>
            <input v-model="createForm.reviewer" data-testid="create-reviewer" />
          </label>
          <label class="cit-field">
            <span>关联宣传活动</span>
            <input v-model.number="createForm.campaign_id" type="number" data-testid="create-campaign" placeholder="如 3" />
          </label>
        </div>
        <p class="cit-muted">勾选受控目录中的授权片段，将按片段文本生成材料段（可再编辑）；提交时后端逐段核对授权与隐私规则。</p>
        <div v-for="f in fragments" :key="f.fragment_id" class="cit-create-frag" :data-testid="`create-frag-row-${f.fragment_id}`">
          <label class="cit-create-check">
            <input type="checkbox" :value="f.fragment_id" v-model="createForm.picked" :data-testid="`create-pick-${f.fragment_id}`" />
            <span class="cit-kind" :class="kindClass(f.kind)">{{ kindLabel(f.kind) }}</span>
            <code>{{ f.fragment_id }}</code> {{ f.title }}
          </label>
          <textarea
            v-if="createForm.picked.includes(f.fragment_id)"
            v-model="createForm.texts[f.fragment_id]"
            rows="3"
            :data-testid="`create-text-${f.fragment_id}`"
          ></textarea>
          <label v-if="createForm.picked.includes(f.fragment_id)" class="cit-inline">
            <input
              type="checkbox"
              :checked="createForm.imageFlags[f.fragment_id] === true"
              @change="createForm.imageFlags[f.fragment_id] = ($event.target as HTMLInputElement).checked"
              :data-testid="`create-image-${f.fragment_id}`"
            />
            作为已有图文（填写配图说明）
          </label>
          <input
            v-if="createForm.picked.includes(f.fragment_id) && createForm.imageFlags[f.fragment_id]"
            v-model="createForm.imageDescs[f.fragment_id]"
            class="cit-create-imgdesc"
            :data-testid="`create-imagedesc-${f.fragment_id}`"
            placeholder="配图说明"
          />
        </div>
        <label class="cit-field">
          <span>送审说明</span>
          <input v-model="createForm.note" data-testid="create-note" />
        </label>
        <div class="page-actions">
          <button type="button" class="btn" data-testid="create-cancel" @click="createOpen = false">取消</button>
          <button type="submit" class="btn primary" data-testid="submit-create" :disabled="busy || !createForm.title.trim() || !createForm.picked.length">
            {{ busy ? '提交中…' : '提交送审（锁定审核版本）' }}
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { citationApi } from '@/api/citation'
import type {
  ClaimRecord,
  CitationFragment,
  MaterialCheck,
  Readiness,
  Receipt,
  ReceiptSummary,
  ScenarioPayload,
  ScopeReview,
} from '@/data/citation-types'

const CASE_ID = 'CITE-CASE-2026-001'
const OLD_RECEIPT = 'SX-20261205-001'

const tabs = [
  { key: 'catalog', label: '受控案例入口' },
  { key: 'receipts', label: '送审凭条 / 审批' },
  { key: 'license', label: '许可更正 / 范围复核' },
  { key: 'archive', label: '原审核员回查' },
] as const
type TabKey = (typeof tabs)[number]['key']

const roles = [
  { key: 'editor', label: '宣传编辑', name: '林晓宣' },
  { key: 'handler', label: '执法承办', name: '孙救火' },
  { key: 'reviewer', label: '原审核员', name: '沈国审' },
  { key: 'entrusted', label: '委托复核人', name: '周复明' },
] as const

const tab = ref<TabKey>('receipts')
const actor = ref('沈国审')
const busy = ref(false)
const message = ref('')
const messageKind = ref<'ok' | 'err'>('ok')

const scenario = ref<ScenarioPayload | null>(null)
const fragmentsResp = ref<{ license: { version: number; issued_by: string }; rule: string } | null>(null)
const fragments = ref<CitationFragment[]>([])
const claims = ref<ClaimRecord[]>([])
const receipts = ref<ReceiptSummary[]>([])
const reviews = ref<ScopeReview[]>([])
const archive = ref<{ items: Array<Record<string, any>> } | null>(null)
const archiveReviewer = ref('沈国审')

const selectedFrags = ref<string[]>([])
const selectedNo = ref<string | null>(null)
const detail = ref<Receipt | null>(null)
const selectedVersion = ref(1)
const currentReadiness = ref<Readiness | null>(null)
const approveResult = ref<Record<string, any> | null>(null)

const resubmitOpen = ref(false)
const resubmitItems = ref<Array<{ content_type: string; title: string; text: string; image_desc: string; fragment_id: string }>>([])
const resubmitNote = ref('')
const reopenFragments = ref<CitationFragment[]>([])

const createOpen = ref(false)
const createForm = reactive<{
  title: string
  reviewer: string
  campaign_id: number | null
  note: string
  picked: string[]
  texts: Record<string, string>
  imageFlags: Record<string, boolean>
  imageDescs: Record<string, string>
}>({
  title: '', reviewer: '沈国审', campaign_id: 3, note: '',
  picked: [], texts: {}, imageFlags: {}, imageDescs: {},
})

const narrowDecisions = reactive<Record<string, string>>({})
const narrowReason = ref('复议信息仍待查：收回可定位地点与当事人姓名片段，仅允许匿名结论段继续使用。')
const narrowInitialized = ref(false)
const narrowResult = ref<Record<string, any> | null>(null)
const usage = ref<any>(null)
const resolveInputs = reactive<Record<string, string>>({})
const readinessCheckedOnce = ref(false)

const currentLicenseFragments = computed<CitationFragment[]>(() => {
  const versions = scenario.value?.license.versions ?? []
  const latest = versions[versions.length - 1]
  return (latest?.fragments ?? []) as CitationFragment[]
})

const activeVersion = computed(() =>
  detail.value?.versions.find((v) => v.version_no === selectedVersion.value) ?? null,
)

const roleHint = computed(() => {
  const name = actor.value.trim()
  if (name === '孙救火') return '承办人身份：可签发/更正许可、核对片段使用、发起并办结范围复核。'
  if (name === '周复明') return '本案获明确委托的复核人：与承办人享有同等引用授权与许可更正权限。'
  if (name === '沈国审') return '原审核员身份：可对指定凭条办理批准/退回，并查验历次送审与批准范围。'
  if (name === '林晓宣') return '宣传编辑身份：可在受控入口领用片段、提交送审、从凭条续报新版本。'
  return '自定义操作人：系统按本案授权名单与凭条审核员逐笔核验，越权操作将被拒绝。'
})

const storySteps = computed(() => {
  const archOld = archive.value?.items.find((i) => i.receipt_no === OLD_RECEIPT)
  const v1 = archOld?.versions?.find((v: any) => v.version_no === 1)
  const v2 = archOld?.versions?.find((v: any) => v.version_no === 2)
  const licenseV = scenario.value?.license.current_version ?? 1
  return [
    { step: 1, label: '编辑领用片段并提交送审（旧稿 v1 已锁定）', done: receipts.value.some((r) => r.receipt_no === OLD_RECEIPT) },
    { step: 2, label: '承办提交缩小范围请求，许可更正为 v2', done: licenseV >= 2 },
    { step: 3, label: '原审核员先尝试批准旧稿 v1 的已有图文', done: Boolean(v1?.attempts?.some((a: any) => a.result === 'blocked')) },
    { step: 4, label: '从宣传送审凭条重新打开表单', done: resubmitOpenedOnce.value || Boolean(v2) },
    { step: 5, label: '继续递交只含匿名结论的一段（v2）', done: Boolean(v2) },
    { step: 6, label: '核对哪些材料仍可发布、谁需重新签认', done: readinessCheckedOnce.value || Boolean(v2) },
    { step: 7, label: '原审核员批准 v2，回查历次批准范围', done: Boolean(v2?.approvals?.length) },
  ]
})
const resubmitOpenedOnce = ref(false)

function isFirstPending(step: number): boolean {
  const firstPending = storySteps.value.find((s) => !s.done)?.step
  return firstPending === step
}

function kindLabel(kind: string): string {
  return {
    locatable_location: '可定位地点',
    party_identity: '当事人姓名',
    anonymous_conclusion: '匿名结论',
  }[kind] ?? kind
}
function kindClass(kind: string): string {
  if (kind === 'anonymous_conclusion') return 'kind-anon'
  if (kind === 'party_identity') return 'kind-name'
  if (kind === 'locatable_location') return 'kind-loc'
  return 'kind-text'
}
function statusClass(status: string): string {
  if (['已批准', '已发布', '已复核', '已认证', '已确认'].includes(status)) return 'ok'
  if (['已退回', '待补正', '已取消'].includes(status)) return 'no'
  if (['复核中', '送审排队', '审批中', '待审核'].includes(status)) return 'warn'
  return 'queue'
}
function attemptResultLabel(result?: string): string {
  return { blocked: '被批准闸门拦截', returned: '已退回', approved: '已批准' }[result ?? ''] ?? (result ?? '已记录')
}
function fragmentStatus(fid: string): string | null {
  const f = currentLicenseFragments.value.find((x) => x.fragment_id === fid)
  return f?.status ?? null
}
function materialFor(key?: string): MaterialCheck | undefined {
  if (!key || !currentReadiness.value) return undefined
  return currentReadiness.value.materials.find((m) => m.item_key === key)
}
function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : '请求失败，请检查后端服务'
}
function flash(text: string, ok = true): void {
  message.value = text
  messageKind.value = ok ? 'ok' : 'err'
}

async function refreshAll(): Promise<void> {
  const [sc, fl, cl, rl, ar] = await Promise.all([
    citationApi.scenario(),
    citationApi.fragments(CASE_ID, actor.value || undefined),
    citationApi.listClaims(),
    citationApi.listReceipts(),
    citationApi.archive(archiveReviewer.value || '沈国审'),
  ])
  scenario.value = sc
  fragmentsResp.value = { license: fl.license, rule: fl.rule }
  fragments.value = fl.fragments
  claims.value = cl.items
  receipts.value = rl.items
  reviews.value = sc.scope_reviews ?? []
  archive.value = ar
  if (!narrowInitialized.value) {
    for (const f of currentLicenseFragments.value) {
      narrowDecisions[f.fragment_id] = f.kind === 'anonymous_conclusion' ? 'authorized' : 'withdrawn'
    }
    narrowInitialized.value = true
  }
}

function switchRole(r: (typeof roles)[number]): void {
  actor.value = r.name
  if (r.key === 'reviewer') archiveReviewer.value = r.name
}

async function resetScenario(): Promise<void> {
  busy.value = true
  try {
    const sc = await citationApi.reset()
    scenario.value = sc
    selectedNo.value = null
    detail.value = null
    currentReadiness.value = null
    approveResult.value = null
    narrowResult.value = null
    usage.value = null
    narrowInitialized.value = false
    readinessCheckedOnce.value = false
    resubmitOpenedOnce.value = false
    await refreshAll()
    flash('演练数据已恢复为验收开场状态：旧稿凭条 SX-20261205-001 v1 排队中，许可 v1 含三个片段。')
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function claimOne(fid: string): Promise<void> {
  await doClaim([fid])
}
async function claimSelected(): Promise<void> {
  await doClaim(selectedFrags.value.slice())
}
async function doClaim(ids: string[]): Promise<void> {
  if (!ids.length) return
  busy.value = true
  try {
    const res = await citationApi.createClaim({
      editor: actor.value.trim() || '林晓宣',
      case_id: CASE_ID,
      campaign_id: 3,
      fragment_ids: ids,
      purpose: '案例引用审批工作台领用',
    })
    if (!res.ok) {
      flash(res.message || '领用失败', false)
    } else {
      flash(res.message || `已领用 ${ids.length} 个片段`)
      selectedFrags.value = []
      await refreshAll()
    }
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function selectReceipt(no: string): Promise<void> {
  selectedNo.value = no
  approveResult.value = null
  tab.value = 'receipts'
  await reloadSelected()
}

async function reloadSelected(preferVersion?: number): Promise<void> {
  if (!selectedNo.value) return
  const d = await citationApi.getReceipt(selectedNo.value)
  detail.value = d.receipt
  const vn = preferVersion ?? d.receipt.current_version
  selectedVersion.value = vn
  const r = await citationApi.readiness(selectedNo.value, vn)
  currentReadiness.value = r.readiness
}

async function selectVersion(vn: number): Promise<void> {
  selectedVersion.value = vn
  approveResult.value = null
  if (selectedNo.value) {
    const r = await citationApi.readiness(selectedNo.value, vn)
    currentReadiness.value = r.readiness
  }
}

async function checkReadiness(): Promise<void> {
  if (!selectedNo.value) return
  busy.value = true
  try {
    await reloadSelected()
    readinessCheckedOnce.value = true
    const rd = currentReadiness.value
    flash(rd
      ? `核对完成：可发布 ${rd.publishable_count} 段、拦截 ${rd.blocked_count} 段；需重新签认：${rd.signoff_requirements.map((s) => `${s.name}（${s.action}）`).join('；') || '无'}`
      : '核对完成')
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function attemptApprove(decision: 'approve' | 'return'): Promise<void> {
  if (!selectedNo.value) return
  busy.value = true
  try {
    const res = await citationApi.approve(selectedNo.value, {
      actor: actor.value.trim(),
      version_no: selectedVersion.value,
      decision,
    })
    approveResult.value = res
    if (res.ok) {
      flash(res.message || '办理完成', true)
    } else {
      flash(res.message || '批准未通过闸门', false)
    }
    await refreshAll()
    await reloadSelected(selectedVersion.value)
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function openResubmit(): Promise<void> {
  if (!selectedNo.value) return
  busy.value = true
  try {
    const rf = await citationApi.reopen(selectedNo.value, selectedVersion.value)
    reopenFragments.value = rf.authorized_fragments
    resubmitItems.value = (rf.form.items as Array<Record<string, any>>).map((it) => ({
      content_type: String(it.content_type ?? 'text'),
      title: String(it.title ?? ''),
      text: String(it.text ?? ''),
      image_desc: String(it.image_desc ?? ''),
      fragment_id: Array.isArray(it.fragment_refs) && it.fragment_refs.length ? String(it.fragment_refs[0]) : '',
    }))
    resubmitNote.value = ''
    resubmitOpen.value = true
    resubmitOpenedOnce.value = true
    if (!resubmitItems.value.length && rf.suggested_anonymous_item) {
      fillAnonymousFrom(rf.suggested_anonymous_item)
    }
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

function fillAnonymous(): void {
  const f = reopenFragments.value.find((x) => x.fragment_id === 'FRAG-CONC-01') ?? fragments.value.find((x) => x.fragment_id === 'FRAG-CONC-01')
  if (!f) {
    flash('当前许可中没有可用的匿名结论片段', false)
    return
  }
  resubmitItems.value = [{
    content_type: 'text', title: '复议案例匿名结论', text: f.text, image_desc: '', fragment_id: f.fragment_id,
  }]
}
function fillAnonymousFrom(item: Record<string, unknown>): void {
  resubmitItems.value = [{
    content_type: String(item.content_type ?? 'text'),
    title: String(item.title ?? '复议案例匿名结论'),
    text: String(item.text ?? ''),
    image_desc: String(item.image_desc ?? ''),
    fragment_id: Array.isArray(item.fragment_refs) ? String((item.fragment_refs as string[])[0] ?? '') : 'FRAG-CONC-01',
  }]
}
function addResubmitItem(): void {
  resubmitItems.value.push({ content_type: 'text', title: '', text: '', image_desc: '', fragment_id: '' })
}

async function submitVersion(): Promise<void> {
  if (!selectedNo.value) return
  const items = resubmitItems.value
    .filter((it) => it.text.trim())
    .map((it) => ({
      content_type: it.content_type,
      title: it.title,
      text: it.text,
      image_desc: it.image_desc,
      fragment_refs: it.fragment_id ? [it.fragment_id] : [],
    }))
  if (!items.length) {
    flash('请至少填写一段正文', false)
    return
  }
  busy.value = true
  try {
    const res = await citationApi.addVersion(selectedNo.value, {
      editor: actor.value.trim() || detail.value?.editor || '林晓宣',
      items,
      note: resubmitNote.value,
    })
    if (!res.ok) {
      flash(res.message || '新版本递交被授权核对拦截', false)
      return
    }
    resubmitOpen.value = false
    flash(res.message || '新版本已递交送审')
    readinessCheckedOnce.value = true
    await refreshAll()
    const newVn = res.receipt?.current_version ?? selectedVersion.value + 1
    selectedVersion.value = newVn
    await reloadSelected(newVn)
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

function openCreate(): void {
  createForm.title = ''
  createForm.reviewer = '沈国审'
  createForm.campaign_id = 3
  createForm.note = ''
  createForm.picked = []
  createForm.texts = {}
  createForm.imageFlags = {}
  createForm.imageDescs = {}
  createOpen.value = true
}

async function submitCreate(): Promise<void> {
  if (!createForm.title.trim()) return
  const items = createForm.picked.map((fid) => {
    const f = fragments.value.find((x) => x.fragment_id === fid)
    const isImage = Boolean(createForm.imageFlags[fid])
    return {
      content_type: isImage ? 'image_text' : 'text',
      title: f?.title ?? fid,
      text: createForm.texts[fid] || f?.text || '',
      image_desc: createForm.imageDescs[fid] || '',
      fragment_refs: [fid],
      citation_text: f?.text || '',
    }
  }).filter((it) => it.text.trim())
  if (!items.length) {
    flash('请勾选片段并保留至少一段文本', false)
    return
  }
  busy.value = true
  try {
    const res = await citationApi.createReceipt({
      title: createForm.title.trim(),
      editor: actor.value.trim() || '林晓宣',
      reviewer: createForm.reviewer.trim() || '沈国审',
      case_id: CASE_ID,
      campaign_id: createForm.campaign_id ?? undefined,
      note: createForm.note,
      items,
    })
    if (!res.ok) {
      flash(res.message || '送审授权核对未通过', false)
      return
    }
    createOpen.value = false
    flash(res.message || '送审成功')
    await refreshAll()
    if (res.receipt?.receipt_no) await selectReceipt(res.receipt.receipt_no)
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function submitNarrow(): Promise<void> {
  const withdraw = currentLicenseFragments.value.filter((f) => narrowDecisions[f.fragment_id] === 'withdrawn').map((f) => f.fragment_id)
  const retain = currentLicenseFragments.value.filter((f) => narrowDecisions[f.fragment_id] === 'authorized').map((f) => f.fragment_id)
  if (!narrowReason.value.trim()) {
    flash('请填写缩小准用范围的原因', false)
    return
  }
  if (!withdraw.length && !retain.length) {
    flash('请为每个片段选择“收回”或“保留授权”', false)
    return
  }
  busy.value = true
  narrowResult.value = null
  try {
    const res = await citationApi.narrow('LIC-CITE-001', {
      actor: actor.value.trim(),
      reason: narrowReason.value.trim(),
      withdraw_fragment_ids: withdraw,
      retain_fragment_ids: retain,
      create_scope_review: true,
    })
    narrowResult.value = res
    if (!res.ok) {
      flash(res.message || '许可更正被拒绝', false)
    } else {
      flash(res.message || '许可已更正并发起范围复核')
    }
    narrowInitialized.value = false
    await refreshAll()
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function loadUsage(fid: string): Promise<void> {
  busy.value = true
  try {
    usage.value = await citationApi.usage(fid)
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function resolveReview(id: string): Promise<void> {
  const conclusion = (resolveInputs[id] ?? '').trim()
  if (!conclusion) {
    flash('请填写复核结论', false)
    return
  }
  busy.value = true
  try {
    const res = await citationApi.resolveReview(id, actor.value.trim(), conclusion)
    if (!res.ok) flash(res.message || '办结失败', false)
    else {
      flash(res.message || '范围复核已办结')
      await refreshAll()
    }
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function loadArchive(): Promise<void> {
  busy.value = true
  try {
    archive.value = await citationApi.archive(archiveReviewer.value.trim() || '沈国审')
  } catch (e) {
    flash(errorMessage(e), false)
  } finally {
    busy.value = false
  }
}

async function goStep(s: { step: number } & Record<string, any>): Promise<void> {
  // 剧情步骤同时把操作身份切到该步的办理角色，保证授权闸门与剧情一致。
  const stepActor: Record<number, string> = {
    1: '林晓宣',
    2: '孙救火',
    3: '沈国审',
    4: '林晓宣',
    5: '林晓宣',
    6: '沈国审',
    7: '沈国审',
  }
  if (stepActor[s.step]) actor.value = stepActor[s.step]
  if (s.step === 1) {
    tab.value = 'catalog'
  } else if (s.step === 2) {
    tab.value = 'license'
  } else if (s.step === 3) {
    tab.value = 'receipts'
    await selectReceipt(OLD_RECEIPT)
    await selectVersion(1)
  } else if (s.step === 4) {
    tab.value = 'receipts'
    await selectReceipt(OLD_RECEIPT)
    await openResubmit()
  } else if (s.step === 5) {
    tab.value = 'receipts'
    await selectReceipt(OLD_RECEIPT)
    const v2 = (archive.value?.items.find((i: any) => i.receipt_no === OLD_RECEIPT)?.versions ?? []).find((v: any) => v.version_no === 2)
    await selectVersion(v2 ? 2 : detail.value?.current_version ?? 1)
  } else if (s.step === 6) {
    tab.value = 'receipts'
    await selectReceipt(OLD_RECEIPT)
    await checkReadiness()
  } else if (s.step === 7) {
    tab.value = 'archive'
    archiveReviewer.value = '沈国审'
    await loadArchive()
  }
}

onMounted(async () => {
  try {
    await refreshAll()
    await selectReceipt(OLD_RECEIPT)
  } catch (e) {
    flash(errorMessage(e), false)
  }
})
</script>

<style scoped>
.citation-page { padding-bottom: 40px; }
.cit-role-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
  background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; margin-bottom: 12px;
}
.cit-role-label { font-size: 13px; color: var(--muted); font-weight: 600; }
.cit-role-btn { min-height: auto !important; padding: 6px 10px; display: inline-flex; flex-direction: column; align-items: center; line-height: 1.25; font-size: 13px; }
.cit-role-btn small { font-size: 11px; opacity: 0.75; }
.cit-actor-input { border: 1px solid #9eafa4; border-radius: 6px; padding: 7px 10px; font: inherit; font-size: 13px; min-width: 150px; }
.cit-role-hint { flex-basis: 100%; font-size: 12px; color: var(--muted); }
.cit-message { border-radius: 8px; padding: 10px 14px; font-size: 13px; margin: 0 0 12px; border: 1px solid; }
.cit-message.ok { background: #eef7f0; border-color: #b7dcc2; color: #1d5c38; }
.cit-message.err { background: #fdf1f0; border-color: #f0c2bd; color: #b42318; }
.cit-steps { list-style: none; display: flex; flex-wrap: wrap; gap: 8px; padding: 0; margin: 0 0 14px; }
.cit-step {
  display: flex; align-items: center; gap: 8px; border: 1px solid var(--border); background: #fff;
  border-radius: 999px; padding: 6px 14px 6px 6px; cursor: pointer; font: inherit; font-size: 12.5px; color: #344e40;
}
.cit-step-no { width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; background: #e6ede7; font-weight: 700; font-size: 12px; }
.cit-steps li.done .cit-step-no { background: #2f7d4f; color: #fff; }
.cit-steps li.active .cit-step { border-color: #ab6e29; box-shadow: 0 0 0 2px rgba(171, 110, 41, 0.15); }
.cit-tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 2px solid var(--border); margin-bottom: 16px; }
.cit-tab {
  border: none; background: transparent; padding: 10px 16px; font: inherit; font-size: 14px; cursor: pointer;
  color: var(--muted); border-bottom: 3px solid transparent; margin-bottom: -2px;
}
.cit-tab.active { color: var(--brand); font-weight: 700; border-bottom-color: var(--brand); }
.cit-panel { display: flex; flex-direction: column; gap: 14px; }
.cit-card { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.cit-card h3 { margin: 0 0 12px; font-size: 16px; }
.cit-card h3 small { font-weight: 400; font-size: 12px; color: var(--muted); }
.cit-grid-2 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 14px; }
@media (max-width: 1100px) { .cit-grid-2 { grid-template-columns: 1fr; } }
.cit-dl { display: grid; grid-template-columns: 110px 1fr; gap: 8px 12px; margin: 0; font-size: 13px; }
.cit-dl dt { color: var(--muted); }
.cit-dl dd { margin: 0; }
.cit-rule-text { line-height: 1.7; }
.cit-entrust { display: inline-block; background: #eef4ee; border: 1px solid #cdded2; border-radius: 6px; padding: 4px 8px; margin: 2px 0; font-size: 12.5px; }
.cit-license-box { margin-top: 12px; background: #f6f9f6; border: 1px solid #d6e2d8; border-radius: 8px; padding: 10px 12px; font-size: 13px; }
.cit-license-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
.cit-license-line { margin: 4px 0; font-size: 12.5px; color: #344e40; }
.cit-entry-rule { font-size: 12px; color: var(--muted); margin: 10px 0 0; }
.cit-pill { display: inline-block; border-radius: 999px; padding: 2px 10px; font-size: 12px; font-weight: 600; white-space: nowrap; }
.cit-pill.ok { background: #e3f3e8; color: #1d5c38; }
.cit-pill.no { background: #fde7e4; color: #b42318; }
.cit-pill.warn { background: #fdf0dc; color: #9a5b13; }
.cit-pill.queue { background: #e8eefc; color: #274690; }
.cit-warn-text { color: #9a5b13; font-size: 12.5px; margin-left: 8px; }
.cit-ok-text { color: #1d5c38; font-weight: 600; }
.cit-no-text { color: #b42318; font-weight: 600; }
.cit-muted { color: var(--muted); font-size: 12.5px; line-height: 1.6; }
.cit-empty { color: var(--muted); font-size: 13px; text-align: center; padding: 22px 0; }
.cit-frag-list { display: flex; flex-direction: column; gap: 10px; }
.cit-frag { border: 1px solid var(--border); border-radius: 8px; padding: 12px; background: #fcfdfc; }
.cit-frag-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cit-frag-head strong { font-size: 14px; }
.cit-pick { margin-left: auto; font-size: 12.5px; color: var(--muted); display: inline-flex; align-items: center; gap: 4px; }
.cit-frag-text { font-size: 13px; line-height: 1.75; margin: 8px 0; }
.cit-frag-meta { font-size: 12px; color: var(--muted); display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 8px; }
.cit-kind { display: inline-block; border-radius: 5px; padding: 2px 8px; font-size: 11.5px; font-weight: 700; white-space: nowrap; }
.kind-anon { background: #e3f3e8; color: #1d5c38; }
.kind-name { background: #fde7e4; color: #b42318; }
.kind-loc { background: #fdf0dc; color: #9a5b13; }
.kind-image { background: #e8eefc; color: #274690; }
.kind-text { background: #eef2f0; color: #344e40; }
.cit-small { min-height: auto !important; padding: 5px 12px; font-size: 12.5px; }
.cit-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.cit-list-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 10px; }
.cit-receipt-layout { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 14px; align-items: start; }
@media (max-width: 1100px) { .cit-receipt-layout { grid-template-columns: 1fr; } }
.cit-receipt-list { padding: 12px; max-height: calc(100vh - 220px); overflow-y: auto; }
.cit-receipt-item { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; font: inherit; }
.cit-receipt-item:hover { border-color: var(--brand); }
.cit-receipt-item.selected { border-color: var(--brand); box-shadow: 0 0 0 2px rgba(23, 88, 73, 0.14); }
.cit-ri-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 13px; }
.cit-ri-title { font-size: 13.5px; font-weight: 600; margin: 4px 0; line-height: 1.5; }
.cit-ri-meta { font-size: 11.5px; color: var(--muted); line-height: 1.5; }
.cit-receipt-detail { min-height: 400px; }
.cit-detail-head { display: flex; justify-content: space-between; gap: 14px; flex-wrap: wrap; align-items: flex-start; }
.cit-detail-head h3 { margin-bottom: 6px; }
.cit-detail-meta { font-size: 12.5px; color: var(--muted); display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 4px; }
.cit-receipt-no { font-family: ui-monospace, monospace; font-weight: 700; color: #163e32; }
.cit-detail-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.cit-version-tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 14px 0 10px; }
.cit-version-tab { border: 1px solid var(--border); background: #fff; border-radius: 999px; padding: 6px 14px; font: inherit; font-size: 12.5px; cursor: pointer; }
.cit-version-tab.active { background: var(--brand); border-color: var(--brand); color: #fff; font-weight: 700; }
.cit-gate { border-radius: 8px; padding: 12px 14px; margin-bottom: 12px; border: 1px solid; }
.cit-gate.ok { background: #f1f8f3; border-color: #b7dcc2; }
.cit-gate.blocked { background: #fdf3f2; border-color: #f0c2bd; }
.cit-gate-summary { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; font-size: 13.5px; }
.cit-gate-summary span { font-size: 12px; color: var(--muted); }
.cit-signoff { list-style: none; padding: 0; margin: 10px 0 6px; display: flex; flex-direction: column; gap: 6px; }
.cit-signoff li { font-size: 13px; line-height: 1.6; background: #fff; border: 1px dashed #d9b38c; border-radius: 6px; padding: 8px 10px; }
.cit-signoff-tag { display: inline-block; background: #ab6e29; color: #fff; border-radius: 4px; font-size: 11px; padding: 1px 7px; margin-right: 6px; }
.cit-guidance { font-size: 12.5px; color: #6b4a1f; margin: 6px 0 0; }
.cit-materials { display: flex; flex-direction: column; gap: 10px; }
.cit-material { border: 1px solid var(--border); border-radius: 8px; padding: 12px; background: #fcfdfc; }
.cit-material.blocked { border-color: #e2a39c; background: #fef7f6; }
.cit-material-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cit-material-head strong { font-size: 14px; }
.cit-item-text { font-size: 13.5px; line-height: 1.8; margin: 8px 0; white-space: pre-wrap; }
.cit-image-desc { font-size: 12.5px; color: #274690; background: #f2f5fd; border-radius: 6px; padding: 6px 10px; margin: 6px 0; }
.cit-item-refs { display: flex; gap: 8px; flex-wrap: wrap; }
.cit-ref { font-size: 12px; background: #eef2f0; border-radius: 5px; padding: 2px 8px; font-style: normal; }
.cit-ref em { font-style: normal; }
.st-ok { color: #1d5c38; }
.st-no { color: #b42318; }
.cit-findings { margin: 8px 0 0; padding-left: 18px; }
.cit-findings li { font-size: 12.5px; color: #b42318; line-height: 1.6; }
.cit-records { margin-top: 14px; }
.cit-records h4 { font-size: 13.5px; margin: 0 0 8px; color: #344e40; }
.cit-attempt, .cit-approval, .cit-review, .cit-archive-receipt {
  border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; font-size: 12.5px; line-height: 1.7; background: #fcfdfc;
}
.cit-scope-box { background: #f4f8f5; border-left: 3px solid var(--brand); border-radius: 4px; padding: 8px 10px; margin-top: 6px; font-size: 12.5px; }
.cit-approve-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-top: 16px; padding-top: 14px; border-top: 1px dashed var(--border); }
.cit-result-block { border-radius: 8px; padding: 12px 14px; margin-top: 12px; border: 1px solid; font-size: 13px; }
.cit-result-block.ok { background: #f1f8f3; border-color: #b7dcc2; }
.cit-result-block.blocked { background: #fdf3f2; border-color: #f0c2bd; }
.cit-result-block ul { margin: 8px 0 0; padding-left: 20px; max-height: 220px; overflow-y: auto; }
.cit-license-version { border: 1px solid var(--border); border-radius: 8px; padding: 12px; margin-bottom: 12px; background: #fcfdfc; }
.cit-license-version.current { border-color: var(--brand); box-shadow: 0 0 0 2px rgba(23, 88, 73, 0.12); }
.cit-lv-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.cit-scope-summary { font-size: 13px; margin: 6px 0; }
.cit-frag-mini { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 12.5px; padding: 6px 0; border-top: 1px dashed #e3e9e5; }
.cit-withdraw-reason { flex-basis: 100%; font-size: 12px; color: #b42318; }
.cit-narrow-row { display: flex; justify-content: space-between; gap: 10px; align-items: center; flex-wrap: wrap; border: 1px solid var(--border); border-radius: 8px; padding: 10px; margin-bottom: 8px; }
.cit-narrow-frag { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.cit-radios { display: flex; gap: 12px; font-size: 13px; }
.cit-radios label { display: inline-flex; align-items: center; gap: 4px; }
.cit-field { display: flex; flex-direction: column; gap: 4px; margin: 10px 0; font-size: 12.5px; color: var(--muted); }
.cit-field input, .cit-field textarea, .cit-field select, .cit-resolve-input, .cit-archive-query input {
  font: inherit; color: #1f2937; border: 1px solid #9eafa4; border-radius: 6px; padding: 8px; background: #fff;
}
.cit-field textarea { resize: vertical; }
.cit-usage-btns { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.cit-usage-panel p { font-size: 13px; }
.cit-resolve-input { flex: 1; min-width: 220px; }
.cit-archive-query { display: flex; gap: 8px; }
.cit-archive-query input { min-width: 160px; }
.cit-archive-receipt h4 { margin: 0 0 4px; font-size: 15px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.cit-archive-version { border-top: 1px dashed var(--border); padding: 10px 0; }
.cit-av-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 12.5px; margin-bottom: 6px; }
.cit-arch-items { margin: 6px 0; }
.cit-arch-item { font-size: 12.5px; line-height: 1.7; padding: 6px 0; border-bottom: 1px dotted #e3e9e5; }
.cit-modal-wide { width: min(760px, 100%); }
.cit-modal-toolbar { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.cit-edit-item { border: 1px solid var(--border); border-radius: 8px; padding: 12px; margin-bottom: 10px; background: #fcfdfc; }
.cit-edit-row { display: flex; gap: 10px; flex-wrap: wrap; }
.cit-edit-row .cit-field { flex: 1; min-width: 140px; }
.cit-edit-row .cit-field.grow { flex: 2; }
.cit-remove { color: #b42318; font-size: 12.5px; margin-top: 4px; }
.cit-create-frag { border: 1px solid var(--border); border-radius: 8px; padding: 10px; margin-bottom: 8px; background: #fcfdfc; }
.cit-create-check { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.cit-create-frag textarea { width: 100%; margin-top: 8px; font: inherit; border: 1px solid #9eafa4; border-radius: 6px; padding: 8px; }
.cit-inline { display: inline-flex; gap: 6px; align-items: center; font-size: 12.5px; color: var(--muted); margin-top: 6px; }
.cit-create-imgdesc { width: 100%; margin-top: 6px; font: inherit; border: 1px solid #9eafa4; border-radius: 6px; padding: 8px; }
</style>
