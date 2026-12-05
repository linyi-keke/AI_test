/* 轻测 · 系统设置
 * GET/PUT /api/settings、POST /api/settings/test；从编辑器带 ?from=editor 进来时保存后给「返回继续运行」。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;

  const SOURCE = {
    database: { label: '本地设置', cls: '' },
    env: { label: '环境变量', cls: 'sun' },
    default: { label: '默认值', cls: 'ghost' }
  };

  const form = $('settingsForm');
  const skeleton = $('settingsSkeleton');
  const errorBox = $('settingsError');
  const saveBtn = $('saveBtn');
  const testBtn = $('testBtn');
  const apiKeyInput = $('apiKey');
  const baseUrlInput = $('baseUrl');
  const modelInput = $('modelName');
  const visionInput = $('vision');
  const clearKeyBtn = $('clearKeyBtn');
  const returnBar = $('returnBar');
  const returnBtn = $('returnBtn');
  const testResult = $('testResult');

  const query = new URLSearchParams(location.search);
  const fromEditor = query.get('from') === 'editor' || isReferrerEditor();

  let current = null;
  let busy = false;
  let clearKey = false;
  let keyVisible = false;

  function isReferrerEditor() {
    try {
      const ref = new URL(document.referrer);
      return ref.origin === location.origin && ref.pathname.indexOf('/editor/') === 0;
    } catch (error) {
      return false;
    }
  }

  function editorReturnUrl() {
    try {
      const saved = sessionStorage.getItem('qc.settingsReturn');
      if (saved && saved.indexOf('/editor/') === 0) return saved;
    } catch (error) { /* ignore */ }
    try {
      const ref = new URL(document.referrer);
      if (ref.origin === location.origin && ref.pathname.indexOf('/editor/') === 0) {
        return ref.pathname + ref.search;
      }
    } catch (error) { /* ignore */ }
    return '/home';
  }

  /* ---------------- 渲染 ---------------- */

  function setFieldError(input, errorEl, message) {
    input.classList.toggle('invalid', Boolean(message));
    errorEl.textContent = message || '';
    errorEl.classList.toggle('show', Boolean(message));
  }

  function updateSource(source) {
    const info = SOURCE[source] || SOURCE.default;
    const chip = $('sourceChip');
    chip.textContent = info.label;
    chip.className = 'chip' + (info.cls ? ' ' + info.cls : '');
    chip.title = source === 'database'
      ? '页面上保存的配置优先'
      : source === 'env'
        ? '来自部署时的环境变量'
        : '代码里的默认值';
  }

  function updateKeyUI() {
    const data = current || {};
    const keySource = data.api_key_source || (data.has_stored_key ? 'user' : 'none');
    const hint = data.api_key_hint || '';

    if (clearKey) {
      apiKeyInput.placeholder = '保存后会清空已保存的 Key';
    } else if (keySource === 'env') {
      apiKeyInput.placeholder = '已由服务器环境变量提供，留空使用；填写则覆盖';
    } else if (keySource === 'user') {
      apiKeyInput.placeholder = '已配置 ' + hint + '，留空不修改';
    } else {
      apiKeyInput.placeholder = '填模型网关的 API Key';
    }

    const keyHint = $('keyHint');
    if (clearKey) {
      keyHint.textContent = '保存后会清空已保存的 Key，下次运行前要重新填。';
    } else if (keySource === 'env') {
      keyHint.textContent = '当前使用服务器环境变量里的 Key（不显示明文）。填写后会保存为你自己的 Key。';
    } else if (keySource === 'user') {
      keyHint.textContent = '已保存 ' + hint + '。留空保持不变，填写则覆盖。';
    } else if (data.source === 'database') {
      keyHint.textContent = '当前使用页面保存的接口地址，还没有 Key。只有不需要鉴权的本地网关可以不填。';
    } else {
      keyHint.textContent = '还没有配置 API Key，填上才能运行。';
    }
    keyHint.classList.toggle('is-warn', clearKey || keySource === 'none');

    clearKeyBtn.hidden = !data.has_stored_key;
    clearKeyBtn.textContent = clearKey ? '取消清除' : '清除已保存的 Key';
  }

  function syncKeyToggle() {
    $('keyEye').style.display = keyVisible ? 'none' : 'block';
    $('keyEyeOff').style.display = keyVisible ? 'block' : 'none';
    apiKeyInput.type = keyVisible ? 'text' : 'password';
    $('toggleKey').setAttribute('aria-label', keyVisible ? '隐藏 API Key' : '显示 API Key');
  }

  function fill(settings) {
    current = settings || {};
    baseUrlInput.value = current.llm_base_url || '';
    modelInput.value = current.llm_model || '';
    visionInput.checked = Boolean(current.llm_supports_vision);
    apiKeyInput.value = '';
    clearKey = false;
    keyVisible = false;
    syncKeyToggle();
    updateKeyUI();
    updateSource(current.source);
    $('paramRounds').textContent = current.max_action_rounds ?? '8';
    $('paramTimeout').textContent = (current.max_step_seconds ?? 120) + ' 秒';
    $('paramHeadless').innerHTML = current.headless
      ? '<span class="badge is-pass">开启</span>'
      : '<span class="badge is-idle">关闭</span>';
    setFieldError(baseUrlInput, $('baseUrlErr'), '');
    setFieldError(modelInput, $('modelErr'), '');
    $('settingsSkeleton').hidden = true;
    form.hidden = false;
  }

  function showTestResult(kind, message) {
    testResult.className = 'test-result ' + kind;
    testResult.innerHTML = App.icon(kind === 'ok' ? 'check' : 'alert', 18) +
      '<span class="test-result-text">' + esc(message) + '</span>';
    testResult.hidden = false;
  }

  function showReturnBar() {
    returnBtn.href = editorReturnUrl();
    returnBar.hidden = false;
    if (typeof returnBar.scrollIntoView === 'function') {
      returnBar.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  /* ---------------- 加载 ---------------- */

  async function load() {
    skeleton.hidden = false;
    form.hidden = true;
    App.hideError(errorBox);
    try {
      const data = await App.api('/api/settings');
      fill(data);
    } catch (error) {
      skeleton.hidden = true;
      if (error.status === 401) return;
      App.showError(errorBox, error.detail || error.message, {
        actionLabel: '重新加载',
        onAction: load
      });
    }
  }

  /* ---------------- 表单 ---------------- */

  function validate() {
    let firstInvalid = null;

    const baseUrl = baseUrlInput.value.trim();
    let baseMessage = '';
    if (!baseUrl) baseMessage = '接口地址不能为空';
    else if (!/^https?:\/\/\S+/i.test(baseUrl)) baseMessage = '接口地址要以 http:// 或 https:// 开头';
    setFieldError(baseUrlInput, $('baseUrlErr'), baseMessage);
    if (baseMessage) firstInvalid = firstInvalid || baseUrlInput;

    const model = modelInput.value.trim();
    const modelMessage = model ? '' : '模型名称不能为空';
    setFieldError(modelInput, $('modelErr'), modelMessage);
    if (modelMessage) firstInvalid = firstInvalid || modelInput;

    if (firstInvalid) {
      firstInvalid.focus();
      return false;
    }
    return true;
  }

  function basePayload() {
    return {
      llm_base_url: baseUrlInput.value.trim(),
      llm_model: modelInput.value.trim(),
      llm_supports_vision: visionInput.checked
    };
  }

  async function testConnection() {
    if (busy) return;
    App.hideError(errorBox);
    testResult.hidden = true;
    if (!validate()) return;

    busy = true;
    App.setBusy(testBtn, true, '正在测试…');
    try {
      const payload = basePayload();
      const key = apiKeyInput.value.trim();
      if (key) payload.api_key = key;
      const result = await App.api('/api/settings/test', { method: 'POST', body: payload });
      const latency = result && result.latency_ms !== null && result.latency_ms !== undefined
        ? result.latency_ms + ' ms'
        : '—';
      showTestResult('ok', '连接成功，耗时 ' + latency + '。');
      App.toast('模型连接正常。');
    } catch (error) {
      if (error.status === 401) return;
      showTestResult('err', error.detail || error.message);
    } finally {
      busy = false;
      App.setBusy(testBtn, false);
    }
  }

  async function saveSettings(event) {
    event.preventDefault();
    if (busy) return;
    App.hideError(errorBox);
    if (!validate()) return;

    busy = true;
    App.setBusy(saveBtn, true, '正在保存…');
    try {
      const payload = basePayload();
      const key = apiKeyInput.value.trim();
      if (key) payload.api_key = key;
      if (clearKey) payload.clear_api_key = true;

      const result = await App.api('/api/settings', { method: 'PUT', body: payload });
      const merged = Object.assign({}, current || {}, (result && typeof result === 'object') ? result : {});
      fill(merged);

      App.toast('设置已保存。');
      if (fromEditor) showReturnBar();
    } catch (error) {
      if (error.status !== 401) {
        App.showError(errorBox, error.detail || error.message);
      }
    } finally {
      busy = false;
      App.setBusy(saveBtn, false);
    }
  }

  form.addEventListener('submit', saveSettings);
  testBtn.addEventListener('click', testConnection);

  $('toggleKey').addEventListener('click', () => {
    keyVisible = !keyVisible;
    syncKeyToggle();
  });

  clearKeyBtn.addEventListener('click', () => {
    if (clearKey) {
      clearKey = false;
    } else {
      clearKey = true;
      apiKeyInput.value = '';
    }
    updateKeyUI();
  });

  apiKeyInput.addEventListener('input', () => {
    if (clearKey && apiKeyInput.value.trim()) clearKey = false;
    updateKeyUI();
  });

  baseUrlInput.addEventListener('input', () => setFieldError(baseUrlInput, $('baseUrlErr'), ''));
  modelInput.addEventListener('input', () => setFieldError(modelInput, $('modelErr'), ''));

  /* ---------------- 启动 ---------------- */

  async function init() {
    const data = await App.initAppPage();
    if (!data) return;
    await load();
  }

  init();
})();
