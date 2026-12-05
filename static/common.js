/* 轻测 · 公共库
 * 暴露 window.App：
 *   api / toast / openModal / closeModal / confirmDialog
 *   escapeHtml / formatDateTime / formatRelative / nowTime
 *   statusLabel / statusClass / statusBadge / hostOf
 *   renderTopbar / initAppPage / requireMe
 *   icon / setBusy / showError / hideError / flash / setLeaveGuard
 * 图标 sprite 与通用确认弹窗也由本文件注入，页面 HTML 只放骨架。
 */
(function () {
  'use strict';

  /* ============================ 图标 sprite ============================ */

  const SPRITE = [
    '<symbol id="i-arrow" viewBox="0 0 24 24"><path d="M5 12h14M13 5l7 7-7 7"/></symbol>',
    '<symbol id="i-arrow-left" viewBox="0 0 24 24"><path d="M19 12H5M11 19l-7-7 7-7"/></symbol>',
    '<symbol id="i-chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></symbol>',
    '<symbol id="i-down" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></symbol>',
    '<symbol id="i-up" viewBox="0 0 24 24"><path d="M12 19V5M5 12l7-7 7 7"/></symbol>',
    '<symbol id="i-dn" viewBox="0 0 24 24"><path d="M12 5v14M19 12l-7 7-7-7"/></symbol>',
    '<symbol id="i-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></symbol>',
    '<symbol id="i-x" viewBox="0 0 24 24"><path d="M18 6L6 18M6 6l12 12"/></symbol>',
    '<symbol id="i-check" viewBox="0 0 24 24"><path d="M20 6L9 17l-5-5"/></symbol>',
    '<symbol id="i-trash" viewBox="0 0 24 24"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></symbol>',
    '<symbol id="i-more" viewBox="0 0 24 24"><path d="M5 12h.01M12 12h.01M19 12h.01" stroke-width="3.2" stroke-linecap="round"/></symbol>',
    '<symbol id="i-eye" viewBox="0 0 24 24"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></symbol>',
    '<symbol id="i-eye-off" viewBox="0 0 24 24"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><path d="M1 1l22 22"/></symbol>',
    '<symbol id="i-play" viewBox="0 0 24 24"><path d="M7 4.8v14.4L19.2 12z"/></symbol>',
    '<symbol id="i-alert" viewBox="0 0 24 24"><path d="M12 3.5l9 16H3z"/><path d="M12 10v4.5M12 17.6h.01"/></symbol>',
    '<symbol id="i-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.8h.01"/></symbol>',
    '<symbol id="i-refresh" viewBox="0 0 24 24"><path d="M20 11a8 8 0 1 0-2.3 6.3"/><path d="M20 5v6h-6"/></symbol>',
    '<symbol id="i-external" viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/></symbol>',
    '<symbol id="i-gear" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 14.5a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></symbol>',
    '<symbol id="i-logout" viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/></symbol>',
    '<symbol id="i-edit" viewBox="0 0 24 24"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></symbol>',
    '<symbol id="i-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></symbol>',
    '<symbol id="i-link" viewBox="0 0 24 24"><path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.2 1.1"/><path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1.2-1.1"/></symbol>',
    '<symbol id="i-folder" viewBox="0 0 24 24"><path d="M3 7.5A2 2 0 0 1 5 5.5h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></symbol>',
    '<symbol id="i-image" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="10" r="1.7"/><path d="M21 16l-4.5-4.5L7 20"/></symbol>'
  ].join('');

  function injectSprite() {
    if (document.getElementById('qc-sprite')) return;
    const wrap = document.createElement('div');
    wrap.id = 'qc-sprite';
    wrap.setAttribute('aria-hidden', 'true');
    wrap.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;pointer-events:none';
    wrap.innerHTML =
      '<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" focusable="false">' +
      SPRITE +
      '</svg>';
    document.body.insertBefore(wrap, document.body.firstChild);
  }

  if (document.body) injectSprite();
  else document.addEventListener('DOMContentLoaded', injectSprite);

  /* ============================ 小工具 ============================ */

  function escapeHtml(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function icon(name, size, cls) {
    const px = size || 18;
    return (
      '<svg class="icon' + (cls ? ' ' + cls : '') + '" width="' + px + '" height="' + px +
      '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' +
      '<use href="#i-' + name + '"></use></svg>'
    );
  }

  function hostOf(url) {
    if (!url) return '';
    try {
      return new URL(url).host;
    } catch (error) {
      return String(url).replace(/^https?:\/\//i, '').split('/')[0];
    }
  }

  function pad2(value) {
    return String(value).padStart(2, '0');
  }

  function toDate(value) {
    if (!value) return null;
    const date = value instanceof Date ? value : new Date(value);
    return isNaN(date.getTime()) ? null : date;
  }

  function nowTime() {
    const date = new Date();
    return pad2(date.getHours()) + ':' + pad2(date.getMinutes());
  }

  function formatDateTime(value) {
    const date = toDate(value);
    if (!date) return '—';
    return pad2(date.getMonth() + 1) + '-' + pad2(date.getDate()) + ' ' +
      pad2(date.getHours()) + ':' + pad2(date.getMinutes());
  }

  function formatRelative(value) {
    const date = toDate(value);
    if (!date) return '';
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    if (diff <= 0) return '刚刚';
    if (diff < 60 * 1000) return '刚刚';
    if (diff < 60 * 60 * 1000) return Math.floor(diff / 60000) + ' 分钟前';

    const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const startOfThat = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
    const dayDiff = Math.round((startOfToday - startOfThat) / 86400000);

    if (dayDiff === 0) return Math.floor(diff / 3600000) + ' 小时前';
    if (dayDiff === 1) return '昨天';
    if (date.getFullYear() === now.getFullYear()) {
      return (date.getMonth() + 1) + ' 月 ' + date.getDate() + ' 日';
    }
    return date.getFullYear() + '-' + pad2(date.getMonth() + 1) + '-' + pad2(date.getDate());
  }

  const STATUS = {
    pass: { label: '通过', cls: 'is-pass' },
    fail: { label: '失败', cls: 'is-fail' },
    failed: { label: '失败', cls: 'is-fail' },
    blocked: { label: '阻断', cls: 'is-blocked' },
    running: { label: '运行中', cls: 'is-running' },
    queued: { label: '排队中', cls: 'is-queued' },
    pending: { label: '未运行', cls: 'is-idle' },
    skipped: { label: '已跳过', cls: 'is-idle' },
    done: { label: '已完成', cls: 'is-done' }
  };

  function statusLabel(status) {
    return (STATUS[status] && STATUS[status].label) || '未运行';
  }

  function statusClass(status) {
    return (STATUS[status] && STATUS[status].cls) || 'is-idle';
  }

  function statusBadge(status, options) {
    const lg = options && options.lg ? ' badge-lg' : '';
    return '<span class="badge ' + statusClass(status) + lg + '">' + escapeHtml(statusLabel(status)) + '</span>';
  }

  /* ============================ 运行步骤渲染（运行页 / 执行页共用） ============================ */

  function formatDuration(value) {
    if (value === null || value === undefined || value === '') return '';
    if (typeof value === 'string') return value;
    const number = Number(value);
    if (!isFinite(number) || number < 0) return '';
    if (number === 0) return '0.0s';
    if (number >= 60) {
      const minutes = Math.floor(number / 60);
      const seconds = Math.round(number % 60);
      return minutes + 'm' + (seconds ? ' ' + seconds + 's' : '');
    }
    if (number >= 1) return number.toFixed(1) + 's';
    return Math.max(1, Math.round(number * 1000)) + 'ms';
  }

  function runAssertHTML(step, index, collapsed) {
    const assertion = step.assert;
    if (!assertion) return '';

    const requirements = Array.isArray(assertion.requirements) ? assertion.requirements : [];
    const metCount = requirements.filter(function (item) { return item && item.met; }).length;
    const passed = assertion.pass !== false;
    const bodyId = 'assert-body-' + index;
    const expanded = !(collapsed && collapsed.has(index));
    const label = requirements.length
      ? '断言 ' + requirements.length + ' 项 · ' + metCount + ' 项满足'
      : '断言';

    let items;
    if (requirements.length) {
      items = '<ul class="assert-list">' + requirements.map(function (item) {
        const met = Boolean(item && item.met);
        return '<li class="assert-item' + (met ? '' : ' no') + '">' +
          '<span class="assert-icon">' + icon(met ? 'check' : 'x', 13) + '</span>' +
          '<div class="assert-item-body">' +
            '<p class="assert-item-text">' + escapeHtml((item && item.item) || '') +
              (item && item.corrected ? ' <span class="assert-flag">已修正</span>' : '') +
            '</p>' +
            (item && item.evidence ? '<p class="assert-evidence">' + escapeHtml(item.evidence) + '</p>' : '') +
          '</div>' +
        '</li>';
      }).join('') + '</ul>';
    } else {
      items = '<p class="assert-empty">这一步没有逐条断言记录。</p>';
    }

    return '<div class="assert">' +
      '<button class="assert-toggle" type="button" data-assert-toggle data-assert-index="' + index + '" ' +
        'aria-expanded="' + (expanded ? 'true' : 'false') + '" aria-controls="' + bodyId + '">' +
        icon(passed ? 'check' : 'alert', 15) +
        '<span>' + escapeHtml(label) + '</span>' +
        '<span class="assert-flag ' + (passed ? 'ok' : 'no') + '">' + (passed ? '整体通过' : '整体未通过') + '</span>' +
        icon('chev', 16, 'chev') +
      '</button>' +
      '<div class="assert-body" id="' + bodyId + '"' + (expanded ? '' : ' hidden') + '>' +
        (assertion.reason ? '<p class="assert-reason">' + escapeHtml(assertion.reason) + '</p>' : '') +
        items +
      '</div>' +
    '</div>';
  }

  function runShotsHTML(step, index) {
    const position = step.position || index + 1;
    function shot(label, url) {
      if (!url) return '';
      return '<figure class="shot">' +
        '<figcaption>' + icon('image', 14) + label + '</figcaption>' +
        '<a href="' + escapeHtml(url) + '" target="_blank" rel="noopener">' +
          '<img class="shot-img" src="' + escapeHtml(url) + '" alt="第 ' + position + ' 步' + label + '" loading="lazy">' +
        '</a>' +
      '</figure>';
    }
    if (!step.before_url && !step.after_url) return '';
    return '<div class="shots">' + shot('开始', step.before_url) + shot('结束', step.after_url) + '</div>';
  }

  function runStepHTML(step, index, collapsed) {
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
      ? '<div class="blocked-reason">' + icon('alert', 16) + '<span>' + escapeHtml(step.blocked_reason) + '</span></div>'
      : '';

    return '<article class="run-step' + stepClass + '">' +
      '<div class="run-step-head">' +
        '<span class="step-num">' + (step.position || index + 1) + '</span>' +
        '<div class="run-step-main">' +
          '<p class="run-step-desc">' + escapeHtml(step.desc || '（没有填写步骤）') + '</p>' +
          (step.expect ? '<p class="run-step-expect"><b>预期</b>' + escapeHtml(step.expect) + '</p>' : '') +
        '</div>' +
        '<div class="run-step-side">' +
          statusBadge(status) +
          (duration ? '<span class="run-step-time">' + escapeHtml(duration) + '</span>' : '') +
        '</div>' +
      '</div>' +
      blocked +
      runAssertHTML(step, index, collapsed) +
      runShotsHTML(step, index) +
    '</article>';
  }

  function runStepsHTML(steps, collapsed) {
    const list = Array.isArray(steps) ? steps : [];
    return list.map(function (step, index) {
      return runStepHTML(step, index, collapsed);
    }).join('');
  }

  /* 绑定断言折叠与截图兜底；同一容器只绑一次，折叠状态用传入的 Set 保存 */
  function bindRunSteps(container, collapsed) {
    if (!container) return;
    container.qcCollapsed = collapsed || new Set();
    if (container.dataset.qcStepsBound === '1') return;
    container.dataset.qcStepsBound = '1';

    container.addEventListener('click', function (event) {
      const toggle = event.target.closest('[data-assert-toggle]');
      if (!toggle) return;
      const body = document.getElementById(toggle.getAttribute('aria-controls'));
      const expanded = toggle.getAttribute('aria-expanded') === 'true';
      const index = Number(toggle.dataset.assertIndex);
      const set = container.qcCollapsed;
      if (set) {
        if (expanded) set.add(index);
        else set.delete(index);
      }
      toggle.setAttribute('aria-expanded', String(!expanded));
      if (body) body.hidden = expanded;
    });

    container.addEventListener('error', function (event) {
      const img = event.target;
      if (!img || img.tagName !== 'IMG' || !img.classList.contains('shot-img')) return;
      const figure = img.closest('.shot');
      if (figure) figure.hidden = true;
    }, true);
  }

  /* ============================ 网络请求 ============================ */

  const state = {
    me: null,
    settingsConfigured: false,
    redirecting: false
  };

  function normalizeError(response, data) {
    let detail = '';
    if (data) {
      if (typeof data.detail === 'string') detail = data.detail;
      else if (Array.isArray(data.detail)) {
        detail = data.detail
          .map(function (item) { return (item && (item.msg || item.message)) || ''; })
          .filter(Boolean)
          .join('；');
      } else if (typeof data.message === 'string') detail = data.message;
    }
    if (!detail) {
      if (response.status === 401) detail = '登录已过期，请重新登录。';
      else if (response.status === 404) detail = '没有找到这个资源，可能已经被删了。';
      else if (response.status >= 500) detail = '服务器出了点问题，再试一次。';
      else detail = '请求没有成功（' + response.status + '），再试一次。';
    }
    const error = new Error(detail);
    error.status = response.status;
    error.detail = detail;
    error.data = data;
    return error;
  }

  function handleUnauthorized() {
    if (state.redirecting) return;
    state.redirecting = true;
    toast('登录已过期，请重新登录。');
    const next = encodeURIComponent(location.pathname + location.search);
    setTimeout(function () {
      location.href = '/login?next=' + next;
    }, 500);
  }

  async function api(path, options) {
    const opts = options || {};
    const headers = Object.assign({ Accept: 'application/json' }, opts.headers || {});
    const init = {
      method: opts.method || 'GET',
      headers: headers,
      credentials: 'same-origin'
    };
    if (opts.body !== undefined && opts.body !== null) {
      if (typeof opts.body === 'string' || opts.body instanceof FormData) {
        init.body = opts.body;
      } else {
        headers['Content-Type'] = 'application/json';
        init.body = JSON.stringify(opts.body);
      }
    }
    if (opts.signal) init.signal = opts.signal;

    let response;
    try {
      response = await fetch(path, init);
    } catch (error) {
      if (error && error.name === 'AbortError') throw error;
      const networkError = new Error('网络好像断了，检查一下连接再试一次。');
      networkError.status = 0;
      networkError.detail = networkError.message;
      throw networkError;
    }

    let data = null;
    const contentType = response.headers.get('content-type') || '';
    if (response.status !== 204 && contentType.indexOf('application/json') >= 0) {
      try {
        data = await response.json();
      } catch (error) {
        data = null;
      }
    }

    if (!response.ok) {
      const requestError = normalizeError(response, data);
      if (response.status === 401 && !opts.skipAuthRedirect) handleUnauthorized();
      throw requestError;
    }
    return data;
  }

  /* ============================ Toast ============================ */

  let toastEl = null;
  let toastTimer = null;

  function ensureToast() {
    if (toastEl && document.body.contains(toastEl)) return toastEl;
    toastEl = document.createElement('div');
    toastEl.className = 'toast';
    toastEl.id = 'appToast';
    toastEl.setAttribute('role', 'status');
    toastEl.setAttribute('aria-live', 'polite');
    toastEl.innerHTML = '<span class="toast-text"></span>' +
      '<button type="button" class="toast-action" hidden></button>';
    document.body.appendChild(toastEl);
    return toastEl;
  }

  function hideToast() {
    clearTimeout(toastTimer);
    if (toastEl) toastEl.classList.remove('show');
  }

  function toast(message, options) {
    const el = ensureToast();
    const opts = options || {};
    clearTimeout(toastTimer);

    el.querySelector('.toast-text').textContent = message;
    const action = el.querySelector('.toast-action');
    if (opts.actionLabel && typeof opts.onAction === 'function') {
      action.textContent = opts.actionLabel;
      action.hidden = false;
      action.onclick = function () {
        hideToast();
        opts.onAction();
      };
    } else {
      action.hidden = true;
      action.onclick = null;
    }

    el.classList.add('show');
    toastTimer = setTimeout(hideToast, opts.duration || 3200);
  }

  /* ============================ 弹窗 ============================ */

  let lastFocus = null;
  let pendingConfirm = null;

  function openModal(target) {
    const modal = typeof target === 'string' ? document.getElementById(target) : target;
    if (!modal) return null;
    lastFocus = document.activeElement;
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.classList.add('modal-open');
    setTimeout(function () {
      const focusable = modal.querySelector('input:not([type="hidden"]), textarea, select, button');
      if (focusable) focusable.focus();
    }, 60);
    return modal;
  }

  function closeModal(target) {
    const modal = typeof target === 'string' ? document.getElementById(target) : target;
    if (!modal || !modal.classList.contains('open')) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    if (!document.querySelector('.modal.open')) document.body.classList.remove('modal-open');
    if (modal.id === 'appConfirm' && pendingConfirm) {
      const pending = pendingConfirm;
      pendingConfirm = null;
      pending.resolve(false);
    }
    if (lastFocus && typeof lastFocus.focus === 'function') {
      try { lastFocus.focus(); } catch (error) { /* ignore */ }
    }
    lastFocus = null;
  }

  function ensureConfirmModal() {
    if (document.getElementById('appConfirm')) return;
    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.id = 'appConfirm';
    modal.setAttribute('aria-hidden', 'true');
    modal.innerHTML =
      '<div class="modal-scrim" data-close></div>' +
      '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="appConfirmTitle" ' +
      'aria-describedby="appConfirmText">' +
      '<h2 id="appConfirmTitle"></h2>' +
      '<p class="modal-sub" id="appConfirmText"></p>' +
      '<div class="modal-actions">' +
      '<button type="button" class="btn btn-ghost" data-close id="appConfirmCancel">再想想</button>' +
      '<button type="button" class="btn btn-danger" id="appConfirmOk">删除</button>' +
      '</div></div>';
    document.body.appendChild(modal);
  }

  function runConfirmOk() {
    const pending = pendingConfirm;
    pendingConfirm = null;
    const modal = document.getElementById('appConfirm');
    if (modal) closeModal(modal);
    if (!pending) return;
    if (typeof pending.onOk === 'function') {
      Promise.resolve()
        .then(pending.onOk)
        .catch(function (error) {
          toast((error && (error.detail || error.message)) || '操作没有成功，再试一次。');
        });
    }
    pending.resolve(true);
  }

  /* 确认弹窗：返回 Promise<boolean>；同时兼容传入 onOk 的写法 */
  function confirmDialog(options) {
    ensureConfirmModal();
    const opts = options || {};
    const modal = document.getElementById('appConfirm');
    document.getElementById('appConfirmTitle').textContent = opts.title || '确认操作？';
    document.getElementById('appConfirmText').textContent = opts.text || '';
    const ok = document.getElementById('appConfirmOk');
    const cancel = document.getElementById('appConfirmCancel');
    ok.textContent = opts.okLabel || '删除';
    ok.className = 'btn ' + (opts.okClass || 'btn-danger');
    cancel.textContent = opts.cancelLabel || '再想想';
    ok.onclick = runConfirmOk;

    return new Promise(function (resolve) {
      pendingConfirm = { resolve: resolve, onOk: opts.onOk };
      openModal(modal);
      setTimeout(function () { ok.focus(); }, 60);
    });
  }

  document.addEventListener('click', function (event) {
    const closer = event.target.closest('[data-close]');
    if (!closer) return;
    const modal = closer.closest('.modal');
    if (!modal) return;
    event.preventDefault();
    closeModal(modal);
  });

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      const openModals = Array.prototype.slice.call(document.querySelectorAll('.modal.open'));
      if (openModals.length) {
        event.preventDefault();
        openModals.forEach(function (modal) { closeModal(modal); });
      }
      closeUserMenu();
      return;
    }
    if (event.key !== 'Tab') return;
    const modal = document.querySelector('.modal.open');
    if (!modal) return;
    const focusable = Array.prototype.slice
      .call(modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled])'))
      .filter(function (el) { return el.offsetParent !== null; });
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });

  /* ============================ 按钮 loading 态 ============================ */

  function setBusy(button, busy, busyText) {
    if (!button) return;
    if (busy) {
      if (!button.dataset.qcHtml) {
        button.dataset.qcHtml = button.innerHTML;
        const width = Math.ceil(button.getBoundingClientRect().width);
        button.dataset.qcWidth = String(width);
        if (width > 0) button.style.minWidth = width + 'px';
      }
      button.disabled = true;
      button.setAttribute('aria-busy', 'true');
      button.innerHTML = '<span class="spinner" aria-hidden="true"></span><span>' +
        escapeHtml(busyText || '正在处理…') + '</span>';
    } else {
      button.disabled = false;
      button.removeAttribute('aria-busy');
      button.style.minWidth = '';
      if (button.dataset.qcHtml) {
        button.innerHTML = button.dataset.qcHtml;
        delete button.dataset.qcHtml;
      }
      delete button.dataset.qcWidth;
    }
  }

  /* ============================ 页面内错误 / 提示 ============================ */

  function showError(target, message, options) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el) return;
    const opts = options || {};
    let actions = '';
    if (opts.linkHref) {
      actions += '<a class="btn btn-secondary btn-sm" href="' + escapeHtml(opts.linkHref) + '">' +
        escapeHtml(opts.linkLabel || '去看看') + '</a>';
    }
    if (opts.actionLabel) {
      actions += '<button type="button" class="btn btn-secondary btn-sm" data-error-action>' +
        escapeHtml(opts.actionLabel) + '</button>';
    }
    el.innerHTML = icon('alert', 20) +
      '<div class="error-body"><p class="error-text">' + escapeHtml(message) + '</p>' +
      (actions ? '<div class="error-actions">' + actions + '</div>' : '') +
      '</div>';
    el.hidden = false;
    if (opts.actionLabel && typeof opts.onAction === 'function') {
      const button = el.querySelector('[data-error-action]');
      if (button) button.addEventListener('click', opts.onAction);
    }
  }

  function hideError(target) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el) return;
    el.hidden = true;
    el.innerHTML = '';
  }

  function showNotice(target, message, options) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el) return;
    const opts = options || {};
    el.innerHTML = icon(opts.icon || 'check', 18) + '<span>' + escapeHtml(message) + '</span>';
    el.hidden = false;
  }

  /* ============================ 跨页提示 ============================ */

  const FLASH_KEY = 'qc.flash';

  function flash(message) {
    try {
      sessionStorage.setItem(FLASH_KEY, JSON.stringify({ message: message, at: Date.now() }));
    } catch (error) { /* ignore */ }
  }

  function flushFlash() {
    let payload = null;
    try {
      const raw = sessionStorage.getItem(FLASH_KEY);
      if (raw) {
        payload = JSON.parse(raw);
        sessionStorage.removeItem(FLASH_KEY);
      }
    } catch (error) {
      payload = null;
    }
    if (payload && payload.message) {
      setTimeout(function () { toast(payload.message); }, 120);
    }
  }

  /* ============================ 离开拦截 ============================ */

  let leaveGuard = null;

  function setLeaveGuard(fn) {
    leaveGuard = typeof fn === 'function' ? fn : null;
  }

  async function maybeLeave() {
    if (!leaveGuard) return true;
    try {
      const allowed = await leaveGuard();
      return allowed !== false;
    } catch (error) {
      return false;
    }
  }

  document.addEventListener('click', function (event) {
    if (!leaveGuard || event.defaultPrevented) return;
    const link = event.target.closest('a[href]');
    if (!link) return;
    if (link.target && link.target !== '_self') return;
    if (link.hasAttribute('download') || link.hasAttribute('data-no-guard')) return;
    const href = link.getAttribute('href');
    if (!href || href.charAt(0) === '#') return;
    if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return;
    event.preventDefault();
    Promise.resolve(leaveGuard()).then(function (allowed) {
      if (allowed !== false) location.href = href;
    }).catch(function () { /* ignore */ });
  });

  /* ============================ 顶栏 ============================ */

  let topbarBound = false;

  function closeUserMenu() {
    const menu = document.getElementById('userMenu');
    const trigger = document.getElementById('userTrigger');
    if (menu) menu.classList.remove('open');
    if (trigger) trigger.setAttribute('aria-expanded', 'false');
  }

  function bindTopbar() {
    const topbar = document.getElementById('topbar');
    if (!topbar || topbarBound) return;
    topbarBound = true;

    topbar.addEventListener('click', async function (event) {
      const trigger = event.target.closest('#userTrigger');
      if (trigger) {
        const menu = document.getElementById('userMenu');
        if (!menu) return;
        const open = !menu.classList.contains('open');
        menu.classList.toggle('open', open);
        trigger.setAttribute('aria-expanded', String(open));
        return;
      }

      const settingsLink = event.target.closest('.user-menu a[href]');
      if (settingsLink) {
        event.preventDefault();
        closeUserMenu();
        if (await maybeLeave()) {
          try {
            if (location.pathname.indexOf('/editor/') === 0) {
              sessionStorage.setItem('qc.settingsReturn', location.pathname + location.search);
            }
          } catch (error) { /* ignore */ }
          location.href = settingsLink.getAttribute('href');
        }
        return;
      }

      const logout = event.target.closest('#menuLogout');
      if (logout) {
        closeUserMenu();
        if (!(await maybeLeave())) return;
        logout.disabled = true;
        try {
          await api('/api/auth/logout', { method: 'POST', skipAuthRedirect: true });
        } catch (error) {
          /* 即使接口失败也回登录页，服务端会按 Cookie 再判断一次 */
        }
        location.href = '/login';
      }
    });

    document.addEventListener('click', function (event) {
      if (!event.target.closest('.user')) closeUserMenu();
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') closeUserMenu();
    });
  }

  function renderTopbar(user) {
    const topbar = document.getElementById('topbar');
    if (!topbar) return;
    topbar.classList.add('topbar');

    const name = user ? (user.display_name || user.nickname || user.username || '') : '';
    const initial = name ? name.slice(0, 1).toUpperCase() : '';

    let right;
    if (user) {
      right =
        '<div class="user">' +
        '<button class="user-trigger" id="userTrigger" type="button" aria-expanded="false" aria-haspopup="menu">' +
        '<span class="avatar" aria-hidden="true">' + escapeHtml(initial) + '</span>' +
        '<span class="user-name">' + escapeHtml(name) + '</span>' +
        icon('down', 16) +
        '</button>' +
        '<div class="user-menu" id="userMenu" role="menu">' +
        '<a href="/settings" role="menuitem">' + icon('gear', 17) + '系统设置</a>' +
        '<button type="button" id="menuLogout" role="menuitem" class="danger">' + icon('logout', 17) + '退出登录</button>' +
        '</div></div>';
    } else {
      right = '<span class="user-skeleton skeleton" aria-hidden="true"></span>';
    }

    topbar.innerHTML =
      '<div class="topbar-inner">' +
      '<a class="brand" href="/home">' +
      '<span class="brand-mark" aria-hidden="true"></span><span>轻测</span>' +
      '</a>' +
      '<span class="topbar-spacer"></span>' +
      right +
      '</div>';
  }

  /* ============================ 页面初始化 ============================ */

  async function initAppPage() {
    renderTopbar(null);
    bindTopbar();

    let data = null;
    try {
      data = await api('/api/auth/me');
    } catch (error) {
      if (error.status === 401) return null;
      toast(error.message || '页面加载失败，刷新试试。');
      return null;
    }

    state.me = (data && data.user) || null;
    state.settingsConfigured = !!(data && data.settings_configured);
    renderTopbar(state.me);
    flushFlash();
    return data;
  }

  /* ============================ 导出 ============================ */

  const App = {
    api: api,
    toast: toast,
    hideToast: hideToast,
    openModal: openModal,
    closeModal: closeModal,
    confirmDialog: confirmDialog,
    escapeHtml: escapeHtml,
    icon: icon,
    hostOf: hostOf,
    nowTime: nowTime,
    formatDateTime: formatDateTime,
    formatRelative: formatRelative,
    statusLabel: statusLabel,
    statusClass: statusClass,
    statusBadge: statusBadge,
    formatDuration: formatDuration,
    runStepsHTML: runStepsHTML,
    bindRunSteps: bindRunSteps,
    renderTopbar: renderTopbar,
    initAppPage: initAppPage,
    requireMe: initAppPage,
    setBusy: setBusy,
    showError: showError,
    hideError: hideError,
    showNotice: showNotice,
    flash: flash,
    setLeaveGuard: setLeaveGuard,
    maybeLeave: maybeLeave,
    state: state
  };

  window.App = App;
})();
