/* 轻测 · 登录态管理
 * 列表 / headed 捕获 / 保存 / 默认项 / 改名 / 删除。
 * 捕获窗口由后端在本机弹出，这里只轮询状态并做页面状态切换。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;
  const POLL_MS = 2000;

  function safeReturnTo(value) {
    if (!value) return '';
    if (value.charAt(0) !== '/' || value.charAt(1) === '/') return '';
    if (value.indexOf('/editor/') !== 0) return '';
    return value;
  }

  const returnTo = safeReturnTo(new URLSearchParams(location.search).get('returnTo'));

  const backToEditor = $('backToEditor');
  const newStateBtn = $('newStateBtn');
  const importStateBtn = $('importStateBtn');
  const pageError = $('pageError');
  const stateCount = $('stateCount');
  const stateMax = $('stateMax');

  const newPanel = $('newPanel');
  const closeNewPanel = $('closeNewPanel');
  const newForm = $('newForm');
  const stateName = $('stateName');
  const stateNameErr = $('stateNameErr');
  const stateUrl = $('stateUrl');
  const stateUrlErr = $('stateUrlErr');
  const newFormError = $('newFormError');
  const cancelNew = $('cancelNew');
  const startCaptureBtn = $('startCaptureBtn');

  const importPanel = $('importPanel');
  const closeImportPanel = $('closeImportPanel');
  const importForm = $('importForm');
  const importName = $('importName');
  const importNameErr = $('importNameErr');
  const importUrl = $('importUrl');
  const importUrlErr = $('importUrlErr');
  const importCookie = $('importCookie');
  const importCookieErr = $('importCookieErr');
  const importFormError = $('importFormError');
  const importTransportHint = $('importTransportHint');
  const cancelImport = $('cancelImport');
  const importSubmit = $('importSubmit');

  const capturePanel = $('capturePanel');
  const captureTitle = $('captureTitle');
  const captureSub = $('captureSub');
  const captureBadge = $('captureBadge');
  const captureTimer = $('captureTimer');
  const captureError = $('captureError');
  const cancelCaptureBtn = $('cancelCapture');
  const saveCaptureBtn = $('saveCapture');

  const captureFailedPanel = $('captureFailedPanel');
  const captureFailedTitle = $('captureFailedTitle');
  const captureFailedText = $('captureFailedText');
  const captureBack = $('captureBack');
  const captureRetry = $('captureRetry');

  const listSection = $('listSection');
  const listCount = $('listCount');
  const stateSkeleton = $('stateSkeleton');
  const stateList = $('stateList');
  const stateEmpty = $('stateEmpty');

  const renameInput = $('renameInput');
  const renameError = $('renameError');
  const renameForm = $('renameForm');
  const renameSubmit = $('renameSubmit');

  const state = {
    items: [],
    count: 0,
    max: 10,
    loading: true,
    mode: 'list',
    capture: null,
    capturePayload: null,
    captureTimer: null,
    captureSaving: false,
    captureDone: false,
    starting: false,
    importBusy: false,
    renameId: null,
    renameBusy: false
  };

  /* ============================ 通用 ============================ */

  function setFieldError(input, errorEl, message) {
    input.classList.toggle('invalid', Boolean(message));
    errorEl.textContent = message || '';
    errorEl.classList.toggle('show', Boolean(message));
  }

  function applyMode() {
    const mode = state.mode;
    newPanel.hidden = mode !== 'new';
    importPanel.hidden = mode !== 'import';
    capturePanel.hidden = mode !== 'capture';
    captureFailedPanel.hidden = mode !== 'failed';
    listSection.hidden = mode === 'capture' || mode === 'failed' ||
      ((mode === 'new' || mode === 'import') && state.items.length === 0);

    const full = state.count >= state.max;
    newStateBtn.disabled = state.loading || full || Boolean(state.capture);
    newStateBtn.title = state.capture
      ? '先完成或取消当前的登录窗口'
      : (full ? '最多保存 ' + state.max + ' 套，先删一套再新建' : '');
    importStateBtn.disabled = state.loading || full || Boolean(state.capture);
    importStateBtn.title = newStateBtn.title;

    if (mode === 'new') {
      $('newPanelTitle').textContent = '新建登录态';
    }
  }

  function updateSummary() {
    stateCount.textContent = state.count + ' 套';
    const full = state.count >= state.max;
    stateMax.textContent = '最多保存 ' + state.max + ' 套' + (full ? ' · 已满' : '');
    newStateBtn.disabled = state.loading || full || Boolean(state.capture);
    newStateBtn.title = state.capture
      ? '先完成或取消当前的登录窗口'
      : (full ? '最多保存 ' + state.max + ' 套，先删一套再新建' : '');
    importStateBtn.disabled = state.loading || full || Boolean(state.capture);
    importStateBtn.title = newStateBtn.title;
  }

  function setMode(mode) {
    if (mode !== 'import' && importCookie) {
      // Cookie 只应停留在当前导入表单里；切走时立即清掉
      importCookie.value = '';
    }
    state.mode = mode;
    applyMode();
  }

  function resetNewForm() {
    newForm.reset();
    stateName.value = '';
    stateUrl.value = '';
    setFieldError(stateName, stateNameErr, '');
    setFieldError(stateUrl, stateUrlErr, '');
    App.hideError(newFormError);
  }

  function resetImportForm() {
    importForm.reset();
    importName.value = '';
    importUrl.value = '';
    importCookie.value = '';
    setFieldError(importName, importNameErr, '');
    setFieldError(importUrl, importUrlErr, '');
    setFieldError(importCookie, importCookieErr, '');
    App.hideError(importFormError);
  }

  function openImportForm() {
    if (state.capture) {
      App.toast('先完成或取消当前的登录窗口');
      return;
    }
    if (state.count >= state.max) {
      App.toast('最多保存 ' + state.max + ' 套，先删一套再新建');
      return;
    }
    App.hideError(pageError);
    if (state.mode !== 'import') resetImportForm();
    importTransportHint.hidden = location.protocol === 'https:';
    setMode('import');
    setTimeout(() => importName.focus(), 60);
  }

  function closeImportForm() {
    resetImportForm();
    setMode(state.items.length ? 'list' : 'new');
  }

  function openNewForm() {
    if (state.capture) {
      App.toast('先完成或取消当前的登录窗口');
      return;
    }
    if (state.count >= state.max) {
      App.toast('最多保存 ' + state.max + ' 套，先删一套再新建');
      return;
    }
    App.hideError(pageError);
    if (state.mode === 'import') resetImportForm();
    if (state.mode !== 'new') resetNewForm();
    setMode('new');
    setTimeout(() => stateName.focus(), 60);
  }

  function closeNewForm() {
    setMode('list');
  }

  /* ============================ 列表 ============================ */

  function profileCardHTML(item) {
    const domains = Array.isArray(item.domains) ? item.domains : [];
    const domainChips = domains.slice(0, 3).map((domain) => (
      '<span class="login-domain" title="' + esc(domain) + '">' + esc(domain) + '</span>'
    )).join('');
    const more = domains.length > 3
      ? '<span class="login-domain is-more">+' + (domains.length - 3) + '</span>'
      : '';
    const host = App.hostOf(item.login_url) || '未填地址';
    const savedAt = item.updated_at ? App.formatDateTime(item.updated_at) : '—';
    const lastUsed = item.last_used_at
      ? App.formatRelative(item.last_used_at) + '用过'
      : '还没用过';
    const pending = item.status && item.status !== 'ready';

    return '<article class="login-state-card rise" data-state-id="' + esc(item.id) + '">' +
      '<div class="login-state-card-head">' +
        '<h3>' + esc(item.name || '未命名登录态') + '</h3>' +
        '<div class="login-state-badges">' +
          (item.is_default ? '<span class="badge is-pass">默认</span>' : '') +
          (pending ? '<span class="badge is-blocked">待完成</span>' : '') +
        '</div>' +
      '</div>' +
      '<p class="login-state-stat">' + domains.length + ' 个域名 · ' + (item.cookie_count || 0) + ' 个 Cookie</p>' +
      '<div class="login-state-domains">' +
        (domainChips + more || '<span class="login-domain is-more">没有域名数据</span>') +
      '</div>' +
      '<div class="login-state-url" title="' + esc(item.login_url || '') + '">' + esc(host) + '</div>' +
      '<div class="login-state-times">' +
        '<span>保存于 ' + esc(savedAt) + '</span>' +
        '<span>最近使用 ' + esc(lastUsed) + '</span>' +
      '</div>' +
      '<div class="login-state-actions">' +
        '<button class="btn btn-secondary btn-sm" type="button" data-state-act="relogin">' +
          App.icon('refresh', 15) + '重新登录' +
        '</button>' +
        (item.is_default ? '' :
          '<button class="btn btn-ghost btn-sm" type="button" data-state-act="default">' +
            App.icon('check', 15) + '设为默认' +
          '</button>') +
        '<button class="btn btn-ghost btn-sm" type="button" data-state-act="rename">' +
          App.icon('edit', 15) + '改名' +
        '</button>' +
        '<button class="btn btn-ghost btn-sm login-state-delete" type="button" data-state-act="delete">' +
          App.icon('trash', 15) + '删除' +
        '</button>' +
      '</div>' +
    '</article>';
  }

  function renderProfiles() {
    listCount.textContent = state.items.length ? '共 ' + state.items.length + ' 套' : '';
    stateEmpty.hidden = state.items.length > 0;
    stateList.hidden = state.items.length === 0;
    if (!state.items.length) {
      stateList.innerHTML = '';
      return;
    }
    stateList.innerHTML = state.items.map(profileCardHTML).join('');
  }

  async function loadProfiles(options) {
    const first = options && options.first;
    state.loading = true;
    if (first) {
      stateSkeleton.hidden = false;
      stateList.hidden = true;
      stateEmpty.hidden = true;
    }
    App.hideError(pageError);

    try {
      const data = await App.api('/api/login-states');
      state.items = data && Array.isArray(data.items) ? data.items : [];
      state.count = data && data.count !== undefined ? data.count : state.items.length;
      state.max = data && data.max !== undefined ? data.max : 10;
      state.loading = false;
      stateSkeleton.hidden = true;
      updateSummary();
      renderProfiles();
      applyMode();
    } catch (error) {
      state.loading = false;
      stateSkeleton.hidden = true;
      if (error.status === 401) return;
      App.showError(pageError, error.detail || error.message, {
        actionLabel: '重新加载',
        onAction: () => loadProfiles({ first: true })
      });
      applyMode();
    }
  }

  /* ============================ 捕获 ============================ */

  function setCaptureBadge(label, className) {
    captureBadge.className = 'badge ' + className;
    captureBadge.textContent = label;
  }

  function renderCapture() {
    const capture = state.capture;
    if (!capture) return;

    const saving = state.captureSaving || capture.status === 'saving';
    if (saving) {
      captureTitle.textContent = '正在读取并保存登录态…';
      captureSub.textContent = '请稍等，不要关闭本页面。保存成功后会自动回到列表。';
      setCaptureBadge('正在保存', 'is-running');
    } else {
      captureTitle.textContent = '已打开浏览器窗口，请完成登录';
      captureSub.textContent = capture.profile_id
        ? '在窗口里重新登录「' + (capture.name || '这套登录态') + '」，完成后回到这里保存。'
        : '在窗口里登录完成后，回到这里点「我已登录，保存登录态」。';
      setCaptureBadge('等待登录', 'is-running');
    }

    const elapsed = Math.max(0, Math.round(Number(capture.elapsed) || 0));
    const timeout = Math.max(1, Math.round((Number(capture.timeout) || 600) / 60));
    captureTimer.textContent = '窗口已打开 ' + elapsed + ' 秒，最多等待 ' + timeout + ' 分钟。';

    saveCaptureBtn.disabled = saving || capture.status !== 'waiting';
    cancelCaptureBtn.disabled = saving;
  }

  function schedulePoll() {
    clearTimeout(state.captureTimer);
    if (!state.capture || state.captureDone) return;
    state.captureTimer = setTimeout(pollCapture, POLL_MS);
  }

  async function pollCapture() {
    const capture = state.capture;
    if (!capture || state.captureDone) return;

    try {
      const next = await App.api('/api/login-states/captures/' + encodeURIComponent(capture.id));
      if (!state.capture || state.capture.id !== capture.id || state.captureDone) return;

      state.capture = next;
      if (next.status === 'closed' || next.status === 'expired') {
        captureFailed(
          next.status === 'expired' ? '登录窗口已经超时关闭' : '登录窗口已经关闭',
          next.status === 'expired'
            ? '超过等待时间没有保存，请重新打开登录页。'
            : '这次没有保存到登录态，请重新打开登录页。'
        );
        return;
      }
      if (next.status === 'cancelled') {
        state.captureDone = true;
        state.capture = null;
        clearTimeout(state.captureTimer);
        setMode(state.items.length ? 'list' : 'new');
        return;
      }
      if (next.status === 'saved') {
        captureSaved();
        return;
      }

      renderCapture();
      schedulePoll();
    } catch (error) {
      if (state.captureDone) return;
      if (error.status === 401) {
        state.captureDone = true;
        return;
      }
      if (state.captureSaving && error.status === 404) {
        // 保存成功后 capture 会从内存里移除，结果以 save 请求为准
        return;
      }
      if (error.status === 404) {
        captureFailed('登录窗口已经关闭', '没有读到窗口状态，可能已经关闭，请重新打开登录页。');
        return;
      }
      App.showError(captureError, '登录窗口状态读取失败，正在自动重试…');
      schedulePoll();
    }
  }

  function captureFailed(title, text) {
    state.captureDone = true;
    state.captureSaving = false;
    clearTimeout(state.captureTimer);
    state.capture = null;
    captureFailedTitle.textContent = title;
    captureFailedText.textContent = text;
    setMode('failed');
    App.setBusy(saveCaptureBtn, false);
    cancelCaptureBtn.disabled = false;
  }

  function captureSaved() {
    state.captureDone = true;
    state.capture = null;
    state.capturePayload = null;
    state.captureSaving = false;
    clearTimeout(state.captureTimer);
    setMode('list');
    App.toast('登录态保存好了。');
    loadProfiles();
  }

  async function startCapture(payload) {
    if (state.capture) {
      App.toast('已经有一个登录窗口开着了，先完成或取消它');
      return;
    }
    if (state.starting) return;
    state.starting = true;
    App.hideError(pageError);
    App.hideError(newFormError);
    App.hideError(captureError);

    if (!payload.profile_id) {
      App.setBusy(startCaptureBtn, true, '正在打开…');
    }

    try {
      const capture = await App.api('/api/login-states/captures', {
        method: 'POST',
        body: payload
      });
      state.capture = capture;
      state.capturePayload = payload;
      state.captureSaving = false;
      state.captureDone = false;
      setMode('capture');
      renderCapture();
      schedulePoll();
      if (!payload.profile_id) resetNewForm();
    } catch (error) {
      if (error.status === 401) return;
      const detail = error.detail || error.message;
      if (payload.profile_id) App.showError(pageError, detail);
      else App.showError(newFormError, detail);
      App.toast(detail);
    } finally {
      state.starting = false;
      if (!payload.profile_id) App.setBusy(startCaptureBtn, false);
    }
  }

  async function saveCapture() {
    if (!state.capture || state.captureSaving) return;
    const captureId = state.capture.id;

    state.captureSaving = true;
    App.hideError(captureError);
    App.setBusy(saveCaptureBtn, true, '正在保存…');
    cancelCaptureBtn.disabled = true;
    renderCapture();

    try {
      const profile = await App.api('/api/login-states/captures/' + encodeURIComponent(captureId) + '/save', {
        method: 'POST',
        body: { is_default: false }
      });
      state.captureDone = true;
      state.capture = null;
      state.capturePayload = null;
      state.captureSaving = false;
      clearTimeout(state.captureTimer);
      setMode('list');
      App.toast('登录态保存好了' + (profile && profile.name ? '：' + profile.name : '。'));
      await loadProfiles();
    } catch (error) {
      state.captureSaving = false;
      if (error.status === 401) return;
      const detail = error.detail || error.message;
      if (error.status === 404) {
        captureFailed('登录窗口已经关闭', detail);
      } else {
        App.showError(captureError, detail);
        App.toast(detail);
        if (state.capture) {
          renderCapture();
          schedulePoll();
        }
      }
    } finally {
      state.captureSaving = false;
      App.setBusy(saveCaptureBtn, false);
      cancelCaptureBtn.disabled = false;
    }
  }

  async function cancelCapture() {
    if (!state.capture) return;
    const captureId = state.capture.id;
    App.setBusy(cancelCaptureBtn, true, '正在取消…');

    try {
      await App.api('/api/login-states/captures/' + encodeURIComponent(captureId), { method: 'DELETE' });
    } catch (error) {
      if (error.status !== 401) App.toast(error.detail || error.message);
    }

    state.captureDone = true;
    state.capture = null;
    state.capturePayload = null;
    state.captureSaving = false;
    clearTimeout(state.captureTimer);
    setMode(state.items.length ? 'list' : 'new');
    App.setBusy(cancelCaptureBtn, false);
  }

  /* ============================ 卡片操作 ============================ */

  function findProfile(id) {
    return state.items.find((item) => String(item.id) === String(id)) || null;
  }

  function relogin(item) {
    App.hideError(pageError);
    startCapture({ profile_id: item.id });
  }

  async function setDefault(item, button) {
    App.hideError(pageError);
    App.setBusy(button, true, '正在设置…');
    try {
      await App.api('/api/login-states/' + encodeURIComponent(item.id), {
        method: 'PUT',
        body: { is_default: true }
      });
      App.toast('已设为默认登录态。');
      await loadProfiles();
    } catch (error) {
      if (error.status !== 401) {
        const detail = error.detail || error.message;
        App.showError(pageError, detail);
        App.toast(detail);
      }
      if (button.isConnected) App.setBusy(button, false);
    }
  }

  function openRename(item) {
    state.renameId = item.id;
    renameInput.value = item.name || '';
    setFieldError(renameInput, renameError, '');
    App.openModal('modalRenameState');
    setTimeout(() => renameInput.focus(), 60);
  }

  function deleteProfile(item) {
    App.confirmDialog({
      title: '删除登录态「' + item.name + '」？',
      text: '删除后，正在使用它的用例需要重新选择登录态。',
      okLabel: '删除',
      onOk: async function () {
        try {
          await App.api('/api/login-states/' + encodeURIComponent(item.id), { method: 'DELETE' });
          App.toast('登录态已删除。');
          await loadProfiles();
        } catch (error) {
          if (error.status === 401) return;
          const detail = error.detail || error.message;
          App.showError(pageError, detail);
          App.toast(detail);
        }
      }
    });
  }

  stateList.addEventListener('click', (event) => {
    const button = event.target.closest('[data-state-act]');
    if (!button) return;
    const card = button.closest('[data-state-id]');
    if (!card) return;
    const item = findProfile(card.dataset.stateId);
    if (!item) return;

    const action = button.dataset.stateAct;
    if (action === 'relogin') relogin(item);
    if (action === 'default') setDefault(item, button);
    if (action === 'rename') openRename(item);
    if (action === 'delete') deleteProfile(item);
  });

  /* ============================ 事件 ============================ */

  newStateBtn.addEventListener('click', openNewForm);
  closeNewPanel.addEventListener('click', closeNewForm);
  cancelNew.addEventListener('click', closeNewForm);
  Array.prototype.forEach.call(document.querySelectorAll('[data-new-state]'), (button) => {
    button.addEventListener('click', openNewForm);
  });

  newForm.addEventListener('submit', (event) => {
    event.preventDefault();
    if (state.capture || state.starting) return;

    const name = stateName.value.trim();
    const loginUrl = stateUrl.value.trim();
    const nameMessage = name ? '' : '给这套登录态起个名字';
    const urlMessage = loginUrl ? '' : '填一下登录页地址';
    setFieldError(stateName, stateNameErr, nameMessage);
    setFieldError(stateUrl, stateUrlErr, urlMessage);
    App.hideError(newFormError);

    if (nameMessage) { stateName.focus(); return; }
    if (urlMessage) { stateUrl.focus(); return; }

    startCapture({ name: name, login_url: loginUrl });
  });

  stateName.addEventListener('input', () => setFieldError(stateName, stateNameErr, ''));
  stateUrl.addEventListener('input', () => setFieldError(stateUrl, stateUrlErr, ''));

  /* ============================ 导入 Cookie ============================ */

  importStateBtn.addEventListener('click', openImportForm);
  closeImportPanel.addEventListener('click', closeImportForm);
  cancelImport.addEventListener('click', closeImportForm);
  Array.prototype.forEach.call(document.querySelectorAll('[data-import-state]'), (button) => {
    button.addEventListener('click', openImportForm);
  });

  importName.addEventListener('input', () => setFieldError(importName, importNameErr, ''));
  importUrl.addEventListener('input', () => setFieldError(importUrl, importUrlErr, ''));
  importCookie.addEventListener('input', () => setFieldError(importCookie, importCookieErr, ''));

  importForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (state.importBusy) return;

    const name = importName.value.trim();
    const loginUrl = importUrl.value.trim();
    const cookieHeader = importCookie.value.trim();

    const nameMessage = name ? '' : '给这套登录态起个名字';
    const urlMessage = !loginUrl
      ? '填一下登录地址'
      : (/^https?:\/\/\S+$/i.test(loginUrl) ? '' : '登录地址要以 http:// 或 https:// 开头');
    const cookieMessage = cookieHeader ? '' : '请粘贴 Cookie';

    setFieldError(importName, importNameErr, nameMessage);
    setFieldError(importUrl, importUrlErr, urlMessage);
    setFieldError(importCookie, importCookieErr, cookieMessage);
    App.hideError(importFormError);

    if (nameMessage) { importName.focus(); return; }
    if (urlMessage) { importUrl.focus(); return; }
    if (cookieMessage) { importCookie.focus(); return; }

    state.importBusy = true;
    App.setBusy(importSubmit, true, '正在保存…');

    try {
      const profile = await App.api('/api/login-states/import', {
        method: 'POST',
        body: {
          name: name,
          login_url: loginUrl,
          cookie_header: cookieHeader
        }
      });
      // 提交成功后立即从 DOM 清掉，避免 Cookie 继续留在页面上
      importCookie.value = '';
      resetImportForm();
      setMode('list');
      App.toast('登录态已导入' + (profile && profile.name ? '：' + profile.name : '。'));
      await loadProfiles();
    } catch (error) {
      if (error.status !== 401) {
        const detail = error.detail || error.message || '导入没有成功，再试一次';
        App.showError(importFormError, detail);
        App.toast(detail);
      }
    } finally {
      state.importBusy = false;
      if (importSubmit.isConnected) App.setBusy(importSubmit, false);
    }
  });

  // 离开页面时清掉输入框里的 Cookie
  window.addEventListener('pagehide', () => {
    if (importCookie) importCookie.value = '';
  });

  cancelCaptureBtn.addEventListener('click', cancelCapture);
  saveCaptureBtn.addEventListener('click', saveCapture);

  captureRetry.addEventListener('click', () => {
    if (!state.capturePayload) {
      setMode(state.items.length ? 'list' : 'new');
      return;
    }
    startCapture(state.capturePayload);
  });

  captureBack.addEventListener('click', () => {
    state.capturePayload = null;
    setMode(state.items.length ? 'list' : 'new');
    loadProfiles();
  });

  renameForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!state.renameId || state.renameBusy) return;

    const name = renameInput.value.trim();
    if (!name) {
      setFieldError(renameInput, renameError, '名字不能为空');
      renameInput.focus();
      return;
    }

    state.renameBusy = true;
    App.setBusy(renameSubmit, true, '正在保存…');
    try {
      await App.api('/api/login-states/' + encodeURIComponent(state.renameId), {
        method: 'PUT',
        body: { name: name }
      });
      App.closeModal($('modalRenameState'));
      App.toast('名字改好了。');
      await loadProfiles();
    } catch (error) {
      if (error.status !== 401) {
        setFieldError(renameInput, renameError, error.detail || error.message || '改名没有成功，再试一次');
      }
    } finally {
      state.renameBusy = false;
      App.setBusy(renameSubmit, false);
    }
  });

  window.addEventListener('beforeunload', (event) => {
    if (!state.capture) return;
    if (state.capture.status !== 'waiting' && state.capture.status !== 'saving') return;
    event.preventDefault();
    event.returnValue = '';
  });

  /* ============================ 启动 ============================ */

  async function init() {
    if (returnTo) {
      backToEditor.href = returnTo;
      backToEditor.hidden = false;
    }

    const data = await App.initAppPage();
    if (!data) return;

    await loadProfiles({ first: true });
    if (state.items.length === 0) {
      setMode('new');
      setTimeout(() => stateName.focus(), 80);
    } else {
      setMode('list');
    }
  }

  init();
})();
