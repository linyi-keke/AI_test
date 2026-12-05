/* 轻测 · 运行详情
 * 路由 /runs/<id>；每 1.5 秒轮询 GET /api/runs/{id}，done/failed 停止，页面隐藏时暂停。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;

  const parts = location.pathname.split('/').filter(Boolean);
  const runId = parts[0] === 'runs' ? parts[1] : '';
  if (!runId) {
    location.href = '/home';
    return;
  }

  const POLL_MS = 1500;
  const stepsBox = $('runSteps');
  const errorBox = $('runError');
  const skeleton = $('runSkeleton');
  const content = $('runContent');

  let run = null;
  let timer = null;
  let stopped = false;
  let errorNotified = false;
  // 轮询重渲染时保留用户折叠断言的状态
  const collapsedAsserts = new Set();

  /* ---------------- 工具 ---------------- */

  function overallStatus(data) {
    if (!data) return 'queued';
    if (data.status === 'queued') return 'queued';
    if (data.status === 'running') return 'running';
    if (data.status === 'failed') return 'fail';
    const summary = data.summary || {};
    if (summary.fail > 0) return 'fail';
    if (summary.blocked > 0) return 'blocked';
    if (data.status === 'done') return 'pass';
    return data.status || 'queued';
  }

  function formatDuration(value) {
    if (value === null || value === undefined || value === '') return '';
    if (typeof value === 'string') return value;
    const number = Number(value);
    if (!isFinite(number) || number < 0) return '';
    if (number >= 60) {
      const minutes = Math.floor(number / 60);
      const seconds = Math.round(number % 60);
      return minutes + 'm' + (seconds ? ' ' + seconds + 's' : '');
    }
    if (number >= 1) return number.toFixed(1) + 's';
    return Math.max(1, Math.round(number * 1000)) + 'ms';
  }

  function returnToEditor() {
    if (run && run.case_id) {
      location.href = '/editor/' + encodeURIComponent(run.case_id);
      return;
    }
    const key = 'qc.runCase.' + runId;
    try {
      const caseId = sessionStorage.getItem(key);
      if (caseId) {
        location.href = '/editor/' + encodeURIComponent(caseId);
        return;
      }
    } catch (error) { /* ignore */ }
    try {
      const ref = new URL(document.referrer);
      if (ref.origin === location.origin && ref.pathname.indexOf('/editor/') === 0) {
        location.href = ref.pathname;
        return;
      }
    } catch (error) { /* ignore */ }
    if (history.length > 1) {
      history.back();
      return;
    }
    location.href = '/home';
  }

  /* ---------------- 渲染 ---------------- */

  function renderHead(data) {
    const total = data.total || (Array.isArray(data.steps) ? data.steps.length : 0);
    const steps = Array.isArray(data.steps) ? data.steps : [];
    const doneCount = steps.filter((step) => ['pass', 'fail', 'blocked'].indexOf(step.status) >= 0).length;
    const status = overallStatus(data);
    const progressClass = data.status === 'done'
      ? 'is-done'
      : data.status === 'failed'
        ? 'is-failed'
        : data.status === 'queued'
          ? 'is-queued'
          : '';
    const percent = data.status === 'done' || data.status === 'failed'
      ? 100
      : total ? Math.round((doneCount / total) * 100) : 0;
    const when = data.started_at || data.created_at;

    let desc = '';
    if (data.status === 'queued') {
      desc = '排队中，马上开始…';
    } else if (data.status === 'running') {
      const current = data.current ? '正在执行第 ' + data.current + ' 步' : '正在执行';
      desc = current + (data.current_desc ? '：<b>' + esc(data.current_desc) + '</b>' : '…');
    } else if (data.status === 'failed') {
      desc = '运行中断了，错误原因见页面顶部的提示。';
    } else {
      desc = total ? '全部 ' + total + ' 步已跑完。' : '这次运行没有步骤。';
    }

    const summary = data.summary || null;
    const summaryHTML = summary
      ? '<div class="summary-row">' +
          '<span class="chip mint">通过 ' + (summary.pass || 0) + '</span>' +
          '<span class="chip coral">失败 ' + (summary.fail || 0) + '</span>' +
          '<span class="chip sun">阻断 ' + (summary.blocked || 0) + '</span>' +
          (summary.skipped ? '<span class="chip ghost">跳过 ' + summary.skipped + '</span>' : '') +
          (summary.total !== undefined ? '<span class="chip ghost">共 ' + summary.total + ' 步</span>' : '') +
        '</div>'
      : '';

    const reportBtn = data.report_url
      ? '<a class="btn btn-secondary btn-sm" href="' + esc(data.report_url) + '" target="_blank" rel="noopener">' +
          App.icon('external', 15) + '打开报告' +
        '</a>'
      : '';

    const meta = data.set_name || data.url
      ? '<div class="run-meta">' +
          (data.set_name ? '<span class="chip ghost">' + esc(data.set_name) + '</span>' : '') +
          (data.url
            ? '<a class="chip link" href="' + esc(data.url) + '" target="_blank" rel="noopener" title="' + esc(data.url) + '">' +
                esc(data.url) +
              '</a>'
            : '') +
        '</div>'
      : '';

    $('runHead').innerHTML =
      '<div class="run-top">' +
        App.statusBadge(status, { lg: true }) +
        (when ? '<span class="run-time">' + esc(App.formatDateTime(when)) + ' 开始</span>' : '') +
        reportBtn +
      '</div>' +
      '<h1 class="run-title">' + esc(data.case_name || '运行详情') + '</h1>' +
      meta +
      '<div class="progress ' + progressClass + '">' +
        '<div class="progress-head"><span>执行进度</span><span><b>' + doneCount + '</b> / ' + total + '</span></div>' +
        '<div class="progress-track"><div class="progress-bar" style="width:' + percent + '%"></div></div>' +
        '<div class="progress-desc">' + desc + '</div>' +
        summaryHTML +
      '</div>';

    $('crumbName').textContent = data.case_name || '运行详情';
    const crumbSet = document.getElementById('crumbSet');
    const crumbSep = document.getElementById('crumbSetSep');
    if (crumbSet && crumbSep) {
      if (data.set_name && data.set_id) {
        crumbSet.textContent = data.set_name;
        crumbSet.href = '/sets/' + encodeURIComponent(data.set_id);
        crumbSet.hidden = false;
        crumbSep.hidden = false;
      } else {
        crumbSet.hidden = true;
        crumbSep.hidden = true;
      }
    }
    document.title = (data.case_name || '运行详情') + ' · 轻测';
  }

  function renderAssert(step, index) {
    const assertion = step.assert;
    if (!assertion) return '';

    const requirements = Array.isArray(assertion.requirements) ? assertion.requirements : [];
    const metCount = requirements.filter((item) => item && item.met).length;
    const passed = assertion.pass !== false;
    const bodyId = 'assert-body-' + index;
    const expanded = !collapsedAsserts.has(index);
    const label = requirements.length
      ? '断言 ' + requirements.length + ' 项 · ' + metCount + ' 项满足'
      : '断言';

    let items;
    if (requirements.length) {
      items = '<ul class="assert-list">' + requirements.map((item) => {
        const met = Boolean(item && item.met);
        return '<li class="assert-item' + (met ? '' : ' no') + '">' +
          '<span class="assert-icon">' + App.icon(met ? 'check' : 'x', 13) + '</span>' +
          '<div class="assert-item-body">' +
            '<p class="assert-item-text">' + esc((item && item.item) || '') +
              (item && item.corrected ? ' <span class="assert-flag">已修正</span>' : '') +
            '</p>' +
            (item && item.evidence ? '<p class="assert-evidence">' + esc(item.evidence) + '</p>' : '') +
          '</div>' +
        '</li>';
      }).join('') + '</ul>';
    } else {
      items = '<p class="assert-empty">这一步没有逐条断言记录。</p>';
    }

    return '<div class="assert">' +
      '<button class="assert-toggle" type="button" data-assert-toggle data-assert-index="' + index + '" aria-expanded="' + (expanded ? 'true' : 'false') + '" aria-controls="' + bodyId + '">' +
        App.icon(passed ? 'check' : 'alert', 15) +
        '<span>' + esc(label) + '</span>' +
        '<span class="assert-flag ' + (passed ? 'ok' : 'no') + '">' + (passed ? '整体通过' : '整体未通过') + '</span>' +
        App.icon('chev', 16, 'chev') +
      '</button>' +
      '<div class="assert-body" id="' + bodyId + '"' + (expanded ? '' : ' hidden') + '>' +
        (assertion.reason ? '<p class="assert-reason">' + esc(assertion.reason) + '</p>' : '') +
        items +
      '</div>' +
    '</div>';
  }

  function renderShots(step, index) {
    const position = step.position || index + 1;
    function shot(label, url) {
      if (!url) return '';
      return '<figure class="shot">' +
        '<figcaption>' + App.icon('image', 14) + label + '</figcaption>' +
        '<a href="' + esc(url) + '" target="_blank" rel="noopener">' +
          '<img class="shot-img" src="' + esc(url) + '" alt="第 ' + position + ' 步' + label + '" loading="lazy">' +
        '</a>' +
      '</figure>';
    }
    if (!step.before_url && !step.after_url) return '';
    return '<div class="shots">' + shot('开始', step.before_url) + shot('结束', step.after_url) + '</div>';
  }

  function stepHTML(step, index) {
    const status = step.status || 'pending';
    const stepClass = status === 'fail'
      ? ' is-fail'
      : status === 'blocked'
        ? ' is-blocked'
        : status === 'running'
          ? ' is-running'
          : '';
    const duration = formatDuration(step.duration);
    const blocked = step.blocked_reason
      ? '<div class="blocked-reason">' + App.icon('alert', 16) + '<span>' + esc(step.blocked_reason) + '</span></div>'
      : '';

    return '<article class="run-step' + stepClass + '">' +
      '<div class="run-step-head">' +
        '<span class="step-num">' + (step.position || index + 1) + '</span>' +
        '<div class="run-step-main">' +
          '<p class="run-step-desc">' + esc(step.desc || '（没有填写步骤）') + '</p>' +
          (step.expect ? '<p class="run-step-expect"><b>预期</b>' + esc(step.expect) + '</p>' : '') +
        '</div>' +
        '<div class="run-step-side">' +
          App.statusBadge(status) +
          (duration ? '<span class="run-step-time">' + esc(duration) + '</span>' : '') +
        '</div>' +
      '</div>' +
      blocked +
      renderAssert(step, index) +
      renderShots(step, index) +
    '</article>';
  }

  function bindImageFallback() {
    Array.prototype.forEach.call(stepsBox.querySelectorAll('img.shot-img'), (img) => {
      img.addEventListener('error', () => {
        const figure = img.closest('.shot');
        if (figure) figure.hidden = true;
      });
    });
  }

  function render() {
    const data = run;
    if (!data) return;

    skeleton.hidden = true;
    content.hidden = false;
    $('notFound').hidden = true;

    renderHead(data);
    const steps = Array.isArray(data.steps) ? data.steps : [];
    $('runToolbar').hidden = steps.length === 0;
    $('runStepCount').textContent = steps.length ? steps.length + ' 步' : '';
    stepsBox.innerHTML = steps.map(stepHTML).join('');
    $('runEmpty').hidden = steps.length > 0;
    bindImageFallback();

    if (data.status === 'failed' || data.error) {
      App.showError(errorBox, data.error || '这次运行没有跑完，看看下面的步骤详情。', {
        actionLabel: '返回编辑',
        onAction: returnToEditor
      });
    } else {
      App.hideError(errorBox);
    }
  }

  function showNotFound() {
    skeleton.hidden = true;
    content.hidden = true;
    App.hideError(errorBox);
    $('notFound').hidden = false;
  }

  /* ---------------- 轮询 ---------------- */

  function schedule() {
    clearTimeout(timer);
    if (stopped || document.hidden) return;
    timer = setTimeout(() => load(), POLL_MS);
  }

  async function load() {
    clearTimeout(timer);
    if (stopped) return;

    try {
      const data = await App.api('/api/runs/' + encodeURIComponent(runId));
      if (!data || !data.id) throw new Error('没有拿到运行信息，刷新试试。');
      run = data;
      render();

      if (data.status === 'done' || data.status === 'failed') {
        stopped = true;
        return;
      }
    } catch (error) {
      if (error.status === 401) {
        stopped = true;
        return;
      }
      if (error.status === 404) {
        stopped = true;
        showNotFound();
        return;
      }
      if (!errorNotified) {
        errorNotified = true;
        App.showError(errorBox, '刷新运行状态失败，正在自动重试…', {
          actionLabel: '立即刷新',
          onAction: () => { stopped = false; load(); }
        });
      }
    }

    schedule();
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      clearTimeout(timer);
      return;
    }
    if (stopped) return;
    load();
  });

  stepsBox.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-assert-toggle]');
    if (!toggle) return;
    const body = document.getElementById(toggle.getAttribute('aria-controls'));
    const expanded = toggle.getAttribute('aria-expanded') === 'true';
    const index = Number(toggle.dataset.assertIndex);
    if (expanded) collapsedAsserts.add(index);
    else collapsedAsserts.delete(index);
    toggle.setAttribute('aria-expanded', String(!expanded));
    if (body) body.hidden = expanded;
  });

  $('refreshBtn').addEventListener('click', () => {
    stopped = false;
    skeleton.hidden = false;
    content.hidden = true;
    load();
  });

  /* ---------------- 启动 ---------------- */

  async function init() {
    const data = await App.initAppPage();
    if (!data) return;
    load();
  }

  init();
})();
