/* 轻测 · 统一执行页（单条 / 批量）
 * /runs/{run_id} 与 /batches/{batch_id} 共用：
 *   顶部/左侧轮询批次（单条时直接轮询 run 并合成一条），右侧轮询选中用例的 steps。
 * 选中写入 ?case=<run_id>；用户手动点过后不再自动跟随 running。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;
  const POLL_MS = 1500;
  const STEP_DONE = ['pass', 'fail', 'blocked'];

  const parts = location.pathname.split('/').filter(Boolean);
  const kind = parts[0] === 'batches' ? 'batch' : (parts[0] === 'runs' ? 'single' : '');
  const execId = parts[1] || '';
  if (!kind || !execId) {
    location.href = '/home';
    return;
  }

  const initialCase = new URLSearchParams(location.search).get('case') || '';

  const crumbEl = $('execCrumb');
  const topEl = $('execTop');
  const listEl = $('execCaseList');
  const sideCountEl = $('execSideCount');
  const headEl = $('execDetailHead');
  const stepsEl = $('execDetailSteps');
  const waitingEl = $('execWaiting');
  const detailLoadingEl = $('execDetailLoading');
  const detailEmptyEl = $('execDetailEmpty');
  const detailEmptyTextEl = $('execDetailEmptyText');
  const detailErrorEl = $('execDetailError');
  const preconditionEl = $('execPrecondition');
  const pageErrorEl = $('execPageError');
  const skeletonEl = $('execSkeleton');
  const contentEl = $('execContent');
  const notFoundEl = $('execNotFound');

  const state = {
    kind: kind,
    id: execId,
    batch: null,
    cases: [],
    casesById: new Map(),
    selectedRunId: null,
    manualSelect: false,
    initialResolved: false,
    initialCase: initialCase,
    detail: null,
    detailRunId: null,
    collapsed: new Set(),
    topSig: '',
    crumbSig: '',
    listSig: '',
    headSig: '',
    stepsSig: '',
    timer: null,
    loading: true,
    inFlight: false,
    stopped: false,
    rerunBusy: false
  };

  /* ============================ 数据辅助 ============================ */

  function isTerminal(status) {
    return status === 'done' || status === 'failed';
  }

  function resultFromSummary(summary) {
    if (!summary) return '';
    if (summary.fail > 0) return 'fail';
    if (summary.blocked > 0) return 'blocked';
    return 'pass';
  }

  function deriveSingleResult(run) {
    if (!run) return '';
    if (run.result) return run.result;
    if (run.status === 'done') return resultFromSummary(run.summary) || 'pass';
    if (run.status === 'failed') return resultFromSummary(run.summary);
    return '';
  }

  function runDuration(run) {
    if (!run) return null;
    if (typeof run.duration === 'number' && isFinite(run.duration)) return run.duration;
    if (!run.started_at || !run.finished_at) return null;
    const started = Date.parse(run.started_at);
    const finished = Date.parse(run.finished_at);
    if (isNaN(started) || isNaN(finished) || finished < started) return null;
    return Math.round((finished - started) / 100) / 10;
  }

  function caseBadgeStatus(item) {
    if (!item) return 'queued';
    if (item.status === 'done' || item.status === 'failed') {
      if (item.result) return item.result;
      return item.status === 'failed' ? 'fail' : 'pass';
    }
    return item.status || 'queued';
  }

  function batchBadgeStatus(batch) {
    if (!batch) return 'queued';
    if (batch.status === 'done' || batch.status === 'failed') {
      if (batch.result) return batch.result;
      return batch.status === 'failed' ? 'fail' : 'pass';
    }
    return batch.status || 'queued';
  }

  function modeLabel(batch) {
    if (!batch) return '';
    if (batch.mode === 'single') return '单条执行';
    if (batch.mode === 'serial') return '逐条执行';
    return '并行 ' + (batch.parallelism || 2) + ' 条';
  }

  function backHref() {
    const setId = state.batch && state.batch.set_id;
    return setId ? '/sets/' + encodeURIComponent(setId) : '/sets';
  }

  function singleToBatch(run) {
    const steps = Array.isArray(run.steps) ? run.steps : [];
    const summary = run.summary || null;
    const result = deriveSingleResult(run);
    const doneCount = steps.filter((step) => STEP_DONE.indexOf(step.status) >= 0).length;
    const finished = isTerminal(run.status);

    return {
      id: run.id || execId,
      set_id: run.set_id || '',
      set_name: run.set_name || '单条执行',
      url: run.url || '',
      mode: 'single',
      parallelism: 0,
      created_at: run.created_at || run.started_at || '',
      status: run.status,
      result: result,
      progress: {
        total: 1,
        done: finished ? 1 : 0,
        running: run.status === 'running' ? 1 : 0,
        queued: run.status === 'queued' ? 1 : 0,
        pass: finished && result === 'pass' ? 1 : 0,
        fail: finished && result === 'fail' ? 1 : 0,
        blocked: finished && result === 'blocked' ? 1 : 0
      },
      can_rerun_failures: false,
      cases: [{
        run_id: run.id || execId,
        case_id: run.case_id || '',
        case_name: run.case_name || '未命名用例',
        position: 1,
        status: run.status,
        result: result,
        current: run.current === null || run.current === undefined ? doneCount : run.current,
        total: run.total || steps.length || 0,
        current_desc: run.current_desc || '',
        duration: runDuration(run),
        error: run.error || '',
        summary: summary,
        report_url: run.report_url || ''
      }]
    };
  }

  function syncUrl() {
    try {
      const url = new URL(location.href);
      if (state.selectedRunId) url.searchParams.set('case', state.selectedRunId);
      else url.searchParams.delete('case');
      history.replaceState(null, '', url.pathname + url.search + url.hash);
    } catch (error) { /* ignore */ }
  }

  function resetDetail() {
    state.detail = null;
    state.detailRunId = null;
    state.headSig = '';
    state.stepsSig = '';
    state.collapsed.clear();
  }

  /* ============================ 选中逻辑 ============================ */

  function preferredRunId() {
    if (!state.cases.length) return null;
    const running = state.cases.find((item) => item.status === 'running');
    if (running) return running.run_id;
    // 没有运行中的用例时保持当前选中，避免批次结束时突然跳回第一条
    if (state.selectedRunId && state.cases.some((item) => item.run_id === state.selectedRunId)) {
      return state.selectedRunId;
    }
    return state.cases[0].run_id;
  }

  function chooseSelection() {
    if (!state.cases.length) {
      const changed = state.selectedRunId !== null;
      state.selectedRunId = null;
      if (changed) {
        resetDetail();
        syncUrl();
      }
      return changed;
    }

    const ids = state.cases.map((item) => item.run_id);
    const preferred = preferredRunId();
    let next;

    if (!state.initialResolved) {
      state.initialResolved = true;
      if (state.initialCase && ids.indexOf(state.initialCase) >= 0) {
        // 刷新时带 ?case：如果它正是自动会选的那条，就继续自动跟随
        state.manualSelect = state.initialCase !== preferred;
        next = state.initialCase;
      } else {
        next = preferred;
      }
    } else if (state.manualSelect) {
      if (state.selectedRunId && ids.indexOf(state.selectedRunId) >= 0) {
        next = state.selectedRunId;
      } else {
        state.manualSelect = false;
        next = preferred;
      }
    } else {
      next = preferred;
    }

    if (next === state.selectedRunId) return false;
    state.selectedRunId = next;
    resetDetail();
    syncUrl();
    return true;
  }

  function selectCase(runId, manual) {
    if (!runId) return;
    if (manual) state.manualSelect = true;
    if (state.selectedRunId === runId) return;

    state.selectedRunId = runId;
    resetDetail();
    syncUrl();
    renderCaseList();
    renderDetailLoading();
    if (state.kind === 'batch') loadDetail(runId);
  }

  /* ============================ 顶部通栏 ============================ */

  function renderCrumb() {
    const batch = state.batch;
    if (!batch) return;
    const setName = batch.set_name || '用例集';
    const sign = setName + '|' + (batch.set_id || '');
    if (sign === state.crumbSig) return;
    state.crumbSig = sign;

    const setCrumb = batch.set_id
      ? '<a href="/sets/' + encodeURIComponent(batch.set_id) + '">' + esc(setName) + '</a>'
      : '<span>' + esc(setName) + '</span>';

    crumbEl.innerHTML =
      '<a href="/home">首页</a><span class="sep">/</span>' +
      '<a href="/sets">用例集管理</a><span class="sep">/</span>' +
      setCrumb +
      '<span class="sep">/</span>' +
      '<span class="current">执行记录</span>';

    document.title = setName + ' · 执行记录 · 轻测';
  }

  function renderTop() {
    const batch = state.batch;
    if (!batch) return;

    const sign = JSON.stringify({
      status: batch.status,
      result: batch.result,
      progress: batch.progress,
      mode: batch.mode,
      parallelism: batch.parallelism,
      url: batch.url,
      setName: batch.set_name,
      createdAt: batch.created_at,
      rerun: batch.can_rerun_failures
    });
    if (sign === state.topSig) return;
    state.topSig = sign;

    const progress = batch.progress || {};
    const total = progress.total || state.cases.length || 0;
    const done = progress.done || 0;
    const terminal = isTerminal(batch.status);
    const percent = terminal ? 100 : (total ? Math.round((done / total) * 100) : 0);
    const status = batchBadgeStatus(batch);

    let progressClass = '';
    if (terminal) {
      progressClass = status === 'fail' ? 'is-failed' : status === 'blocked' ? 'is-blocked' : 'is-done';
    } else if (batch.status === 'queued') {
      progressClass = 'is-queued';
    }

    const stats = [
      ['is-pass', '通过', progress.pass || 0],
      ['is-fail', '失败', progress.fail || 0],
      ['is-blocked', '阻断', progress.blocked || 0],
      ['is-running', '运行中', progress.running || 0],
      ['is-queued', '排队', progress.queued || 0]
    ].map((item) => '<span class="badge ' + item[0] + '">' + item[1] + ' ' + item[2] + '</span>').join('');

    const rerunBtn = batch.can_rerun_failures
      ? '<button class="btn btn-secondary btn-sm" id="execRerunBtn" type="button">' +
          App.icon('refresh', 15) + '重跑失败项' +
        '</button>'
      : '';

    topEl.innerHTML =
      '<div class="exec-top-head">' +
        '<div class="exec-top-title">' +
          '<div class="eyebrow">Execution</div>' +
          '<h1 class="exec-title">' + esc(batch.set_name || '执行记录') + '</h1>' +
        '</div>' +
        App.statusBadge(status, { lg: true }) +
      '</div>' +
      '<div class="exec-meta">' +
        '<span>' + total + ' 条用例</span>' +
        (batch.url
          ? '<span class="exec-meta-sep">·</span>' +
            '<span class="exec-url" title="' + esc(batch.url) + '">' + esc(batch.url) + '</span>'
          : '') +
        '<span class="exec-meta-sep">·</span><span>' + esc(modeLabel(batch)) + '</span>' +
        (batch.created_at
          ? '<span class="exec-meta-sep">·</span><span>' + esc(App.formatDateTime(batch.created_at)) + ' 开始</span>'
          : '') +
      '</div>' +
      '<div class="progress ' + progressClass + '">' +
        '<div class="progress-head"><span>总进度</span><span><b>' + done + '</b> / ' + total + '</span></div>' +
        '<div class="progress-track"><div class="progress-bar" style="width:' + percent + '%"></div></div>' +
        '<div class="summary-row exec-stats">' + stats + '</div>' +
      '</div>' +
      '<div class="exec-actions">' + rerunBtn +
        '<a class="btn btn-ghost btn-sm" href="' + backHref() + '">' +
          App.icon('arrow-left', 15) + '返回用例集' +
        '</a>' +
      '</div>';
  }

  /* ============================ 左侧用例列表 ============================ */

  function caseCardHTML(item) {
    const status = caseBadgeStatus(item);
    const active = state.selectedRunId === item.run_id;
    let className = 'exec-case';
    if (active) className += ' is-active';
    if (status === 'fail') className += ' is-fail';
    else if (status === 'blocked') className += ' is-blocked';
    else if (status === 'running') className += ' is-running';

    const current = item.current || 0;
    const total = item.total || 0;
    const summary = item.summary || null;
    const skippedAll = Boolean(summary && summary.total > 0 && summary.skipped >= summary.total);
    const blockedBeforeStart = item.result === 'blocked' && !current;
    const duration = skippedAll || blockedBeforeStart ? '' : App.formatDuration(item.duration);
    const progressText = skippedAll || blockedBeforeStart || !total ? '未执行' : current + '/' + total + ' 步';

    return '<button type="button" class="' + className + '" data-run-id="' + esc(item.run_id) + '"' +
      (active ? ' aria-current="true"' : '') + '>' +
      '<span class="exec-case-top">' +
        '<span class="exec-case-name">' + esc(item.case_name || '未命名用例') + '</span>' +
        App.statusBadge(status) +
      '</span>' +
      '<span class="exec-case-meta">' + esc(progressText) +
        (duration ? ' · ' + esc(duration) : '') +
      '</span>' +
    '</button>';
  }

  function renderCaseList() {
    const sign = state.selectedRunId + '|' + state.cases.map((item) => [
      item.run_id, item.case_name, item.status, item.result, item.current, item.total, item.duration,
      item.summary ? item.summary.skipped : ''
    ].join(',')).join(';');
    sideCountEl.textContent = '（' + state.cases.length + '）';
    if (sign === state.listSig) return;
    state.listSig = sign;

    const scrollTop = listEl.scrollTop;
    const scrollLeft = listEl.scrollLeft;
    listEl.innerHTML = state.cases.map(caseCardHTML).join('');
    listEl.scrollTop = scrollTop;
    listEl.scrollLeft = scrollLeft;
  }

  /* ============================ 右侧详情 ============================ */

  function dependencyStatusBadge(status) {
    const map = {
      passed: { label: '通过', cls: 'is-pass' },
      failed: { label: '失败', cls: 'is-fail' },
      running: { label: '运行中', cls: 'is-running' },
      missing: { label: '缺失', cls: 'is-blocked' }
    };
    const info = map[status] || { label: '未知', cls: 'is-idle' };
    return '<span class="badge ' + info.cls + '">' + info.label + '</span>';
  }

  function loginStateStatusBadge(loginState) {
    const status = String(loginState.status || '');
    const reason = String(loginState.reason || '');
    if (status === 'used' || status === 'injected' || status === 'ready') {
      return '<span class="badge is-pass">已注入</span>';
    }
    if (status === 'pending' || status === 'unsaved' || status === 'not_saved' ||
        /没有保存|未保存|还没保存/.test(reason)) {
      return '<span class="badge is-blocked">未保存</span>';
    }
    return '<span class="badge is-blocked">不可用</span>';
  }

  function preconditionHTML(precondition) {
    if (!precondition) return '';

    const met = precondition.met === undefined
      ? !precondition.blocked_reason
      : Boolean(precondition.met);
    const dependency = precondition.dependency || null;
    const check = precondition.check || null;
    const parts = [];

    parts.push(
      '<header class="precondition-head">' +
        '<span class="precondition-title">前置条件</span>' +
        (met ? '<span class="badge is-pass">已满足</span>' : App.statusBadge('blocked')) +
      '</header>'
    );

    if (precondition.text) {
      parts.push('<p class="precondition-text">' + esc(precondition.text) + '</p>');
    }

    if (dependency) {
      parts.push(
        '<div class="precondition-row">' +
          '<span class="precondition-label">依赖用例</span>' +
          '<span class="precondition-name">' + esc(dependency.case_name || '原依赖用例') + '</span>' +
          dependencyStatusBadge(dependency.status) +
        '</div>'
      );
      if (dependency.reason) {
        parts.push('<p class="precondition-reason">' + esc(dependency.reason) + '</p>');
      }
    }

    if (precondition.login_state) {
      const loginState = precondition.login_state;
      parts.push(
        '<div class="precondition-row">' +
          '<span class="precondition-label">登录态</span>' +
          '<span class="precondition-name">' + esc(loginState.name || '原登录态') + '</span>' +
          loginStateStatusBadge(loginState) +
        '</div>'
      );
      if (loginState.reason) {
        parts.push('<p class="precondition-reason">' + esc(loginState.reason) + '</p>');
      }
    }

    if (precondition.text || check) {
      parts.push(
        '<div class="precondition-row">' +
          '<span class="precondition-label">页面检查</span>' +
          (check
            ? (check.met
              ? '<span class="badge is-pass">已满足</span>'
              : '<span class="badge is-fail">未满足</span>')
            : '<span class="badge is-idle">未检查</span>') +
        '</div>'
      );

      if (check && check.reason) {
        parts.push('<p class="precondition-reason">' + esc(check.reason) + '</p>');
      }
      if (check && check.evidence) {
        parts.push('<p class="precondition-evidence">' + esc(check.evidence) + '</p>');
      }
    }

    if (!met) {
      parts.push(
        '<div class="precondition-blocked">' + App.icon('alert', 16) +
          '<span>' + esc(precondition.blocked_reason || '前置条件不满足，本次没有执行步骤。') + '</span>' +
        '</div>'
      );
    }

    return '<section class="precondition-card' + (met ? '' : ' is-blocked') + '" aria-label="前置条件">' +
      parts.join('') +
    '</section>';
  }

  function renderDetailLoading() {
    headEl.innerHTML = '';
    App.hideError(detailErrorEl);
    preconditionEl.hidden = true;
    preconditionEl.innerHTML = '';
    stepsEl.innerHTML = '';
    waitingEl.hidden = true;
    waitingEl.classList.remove('is-warn');
    detailEmptyEl.hidden = true;
    detailLoadingEl.hidden = false;
  }

  function renderDetail() {
    const run = state.detail;
    if (!run || state.detailRunId !== state.selectedRunId) return;

    const item = state.casesById.get(String(state.selectedRunId)) || {};
    const steps = Array.isArray(run.steps) ? run.steps : [];
    const totalSteps = run.total || steps.length || item.total || 0;
    const rawDuration = App.formatDuration(item.duration) || App.formatDuration(runDuration(run));
    const report = run.report_url || item.report_url || '';
    const errorText = run.error || item.error || '';
    const skippedAll = steps.length > 0 && steps.every((step) => step.status === 'skipped');
    const preconditionBlocked = Boolean(run.precondition && run.precondition.met === false);
    const duration = skippedAll || preconditionBlocked ? '' : rawDuration;
    // 右侧详情以 run 自己的状态为准，批次列表可能慢一拍
    const status = caseBadgeStatus({
      status: run.status,
      result: item.result || deriveSingleResult(run)
    });

    /* 头部 / 错误 / 前置条件 / 等待提示 */
    const headSig = JSON.stringify({
      id: run.id,
      status: run.status,
      result: run.result,
      current: run.current,
      currentDesc: run.current_desc,
      total: totalSteps,
      error: errorText,
      report: report,
      itemStatus: item.status,
      itemResult: item.result,
      duration: duration,
      skippedAll: skippedAll,
      precondition: run.precondition || null
    });

    if (headSig !== state.headSig) {
      state.headSig = headSig;

      let meta = '';
      if (skippedAll) {
        meta = '前置条件不满足，未执行步骤';
      } else if (run.status === 'queued') {
        meta = '排队中，马上开始…';
      } else if (run.status === 'running') {
        meta = run.current
          ? '正在执行第 ' + run.current + ' / ' + totalSteps + ' 步' +
            (run.current_desc ? '：' + run.current_desc : '')
          : '正在准备第一步…';
      } else if (totalSteps) {
        meta = '共 ' + totalSteps + ' 步';
      }

      const reportBtn = report
        ? '<a class="btn btn-secondary btn-sm" href="' + esc(report) + '" target="_blank" rel="noopener">' +
            App.icon('external', 15) + '打开报告' +
          '</a>'
        : '';

      headEl.innerHTML =
        '<div class="exec-detail-row">' +
          '<div class="exec-detail-title">' +
            '<h2>' + esc(run.case_name || item.case_name || '未命名用例') + '</h2>' +
            App.statusBadge(status, { lg: true }) +
            (duration ? '<span class="exec-detail-time">' + esc(duration) + '</span>' : '') +
          '</div>' +
          (reportBtn ? '<div class="exec-detail-actions">' + reportBtn + '</div>' : '') +
        '</div>' +
        (meta ? '<p class="exec-detail-meta">' + esc(meta) + '</p>' : '');

      if (!preconditionBlocked && (run.status === 'failed' || errorText)) {
        App.showError(detailErrorEl, errorText || '这次运行没有跑完，看看下面的步骤详情。');
      } else {
        App.hideError(detailErrorEl);
      }

      const preHTML = preconditionHTML(run.precondition);
      preconditionEl.innerHTML = preHTML;
      preconditionEl.hidden = !preHTML;

      const showSkippedBanner = skippedAll && !preconditionBlocked;
      waitingEl.classList.toggle('is-warn', showSkippedBanner);
      waitingEl.hidden = run.status !== 'queued' && !showSkippedBanner;
      if (run.status === 'queued') {
        waitingEl.innerHTML = App.icon('clock', 16) +
          '<span>排队中，马上开始。步骤结果出来后会自动刷新。</span>';
      } else if (showSkippedBanner) {
        waitingEl.innerHTML = App.icon('alert', 16) +
          '<span>前置条件不满足，未执行步骤</span>';
      }
    }

    /* 步骤卡片 */
    const stepsSig = JSON.stringify(steps);
    if (stepsSig !== state.stepsSig) {
      state.stepsSig = stepsSig;
      stepsEl.innerHTML = App.runStepsHTML(steps, state.collapsed);
      App.bindRunSteps(stepsEl, state.collapsed);
    }
    detailEmptyEl.hidden = steps.length > 0 || run.status === 'queued';
    detailEmptyTextEl.textContent = run.status === 'running'
      ? '正在准备第一步，稍等一下。'
      : '这次运行没有步骤记录。';

    detailLoadingEl.hidden = true;
  }

  async function loadDetail(runId) {
    if (state.kind !== 'batch') return;
    try {
      const run = await App.api('/api/runs/' + encodeURIComponent(runId));
      if (state.selectedRunId !== runId) return;
      if (!run || !run.id) throw new Error('没有拿到运行信息，刷新试试。');
      state.detail = run;
      state.detailRunId = runId;
      // 上一次网络抖动留下的错误条，成功后清掉
      if (!run.error && run.status !== 'failed') App.hideError(detailErrorEl);
      renderDetail();
    } catch (error) {
      if (state.selectedRunId !== runId) return;
      if (error.status === 401) {
        state.stopped = true;
        return;
      }
      if (error.status === 404) {
        detailLoadingEl.hidden = true;
        App.showError(detailErrorEl, '没有找到这条用例的运行记录，它可能已经被清理了。');
        return;
      }
      detailLoadingEl.hidden = true;
      App.showError(detailErrorEl, '加载步骤失败，正在自动重试…', {
        actionLabel: '立即刷新',
        onAction: () => loadDetail(runId)
      });
    }
  }

  /* ============================ 数据应用 ============================ */

  function prepareBatch(batch) {
    if (!batch || !batch.id) throw new Error('没有拿到执行信息，刷新试试。');
    state.batch = batch;
    state.cases = Array.isArray(batch.cases) ? batch.cases : [];
    state.casesById = new Map(state.cases.map((item) => [String(item.run_id), item]));

    if (contentEl.hidden) {
      contentEl.hidden = false;
      notFoundEl.hidden = true;
    }
    skeletonEl.hidden = true;
    state.loading = false;

    renderCrumb();
    renderTop();
    if (chooseSelection()) renderDetailLoading();
    renderCaseList();
  }

  function applySingle(run) {
    const batch = singleToBatch(run);
    prepareBatch(batch);
    if (state.selectedRunId === state.cases[0].run_id) {
      state.detail = run;
      state.detailRunId = state.selectedRunId;
      renderDetail();
    }
  }

  /* ============================ 轮询 ============================ */

  function schedule() {
    clearTimeout(state.timer);
    if (state.stopped || document.hidden) return;
    state.timer = setTimeout(tick, POLL_MS);
  }

  function retryNow() {
    state.stopped = false;
    App.hideError(pageErrorEl);
    tick();
  }

  function showNotFound() {
    state.stopped = true;
    skeletonEl.hidden = true;
    contentEl.hidden = true;
    App.hideError(pageErrorEl);
    notFoundEl.hidden = false;
    $('execBackSet').setAttribute('href', backHref());
  }

  function handleTopError(error) {
    state.loading = false;
    skeletonEl.hidden = true;
    App.showError(pageErrorEl, error.detail || error.message, {
      actionLabel: '立即重试',
      onAction: retryNow
    });
  }

  async function tick() {
    clearTimeout(state.timer);
    if (state.stopped || document.hidden || state.inFlight) return;
    state.inFlight = true;

    let terminal = false;
    let fatal = false;

    try {
      if (state.kind === 'batch') {
        const batch = await App.api('/api/batches/' + encodeURIComponent(state.id));
        prepareBatch(batch);
        terminal = isTerminal(batch.status);
      } else {
        const run = await App.api('/api/runs/' + encodeURIComponent(state.id));
        if (!run || !run.id) throw new Error('没有拿到执行信息，刷新试试。');
        applySingle(run);
        terminal = isTerminal(run.status);
      }
      if (!pageErrorEl.hidden) App.hideError(pageErrorEl);
    } catch (error) {
      if (error.status === 401) {
        state.stopped = true;
        fatal = true;
      } else if (error.status === 404) {
        showNotFound();
        fatal = true;
      } else {
        handleTopError(error);
      }
    }

    if (!fatal && state.kind === 'batch' && state.selectedRunId) {
      await loadDetail(state.selectedRunId);
    }

    state.inFlight = false;
    if (fatal || state.stopped) return;
    if (terminal) {
      state.stopped = true;
      return;
    }
    schedule();
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      clearTimeout(state.timer);
      return;
    }
    if (state.stopped) return;
    tick();
  });

  /* ============================ 交互 ============================ */

  listEl.addEventListener('click', (event) => {
    const card = event.target.closest('[data-run-id]');
    if (!card) return;
    selectCase(card.dataset.runId, true);
  });

  topEl.addEventListener('click', (event) => {
    if (!event.target.closest('#execRerunBtn')) return;
    rerunFailures();
  });

  async function rerunFailures() {
    if (state.rerunBusy || state.kind !== 'batch') return;
    const button = $('execRerunBtn');
    state.rerunBusy = true;
    App.setBusy(button, true, '正在创建…');
    App.hideError(pageErrorEl);

    try {
      const result = await App.api('/api/batches/' + encodeURIComponent(state.id) + '/rerun', {
        method: 'POST'
      });
      const batchId = result && (result.batch_id || result.id);
      if (!batchId) throw new Error('没有拿到新批次 ID，再试一次。');
      location.href = '/batches/' + encodeURIComponent(batchId);
      return;
    } catch (error) {
      if (error.status !== 401) {
        const detail = error.detail || error.message;
        App.showError(pageErrorEl, detail);
        App.toast(detail);
      }
      state.rerunBusy = false;
      if (button && button.isConnected) App.setBusy(button, false);
    }
  }

  /* ============================ 启动 ============================ */

  async function init() {
    const data = await App.initAppPage();
    if (!data) return;
    tick();
  }

  init();
})();
