/* 轻测 · 用例编辑 / 运行
 * 路由 /editor/<id>；GET/PUT/DELETE /api/cases/{id}；运行 POST /api/cases/{id}/runs。
 * 运行前若有改动先保存；无地址禁用运行；Ctrl/Cmd+S 保存；有改动离开要确认。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;

  const parts = location.pathname.split('/').filter(Boolean);
  const caseId = parts[0] === 'editor' ? parts[1] : '';
  if (!caseId) {
    location.href = '/home';
    return;
  }

  const titleInput = $('caseTitle');
  const urlInput = $('caseUrl');
  const stepList = $('stepList');
  const saveState = $('saveState');
  const editorBody = $('editorBody');
  const editorSkeleton = $('editorSkeleton');
  const editorError = $('editorError');
  const preconditionInput = $('casePrecondition');
  const preconditionCount = $('preconditionCount');
  const dependencySelect = $('caseDependency');
  const dependencyHelp = $('dependencyHelp');
  const dependencyChainEl = $('dependencyChain');
  const dependencyError = $('dependencyError');
  const depRunHint = $('depRunHint');
  const useLoginState = $('useLoginState');
  const loginStateBody = $('loginStateBody');
  const loginStateSelectWrap = $('loginStateSelectWrap');
  const loginStateSelect = $('loginStateSelect');
  const loginStateSingle = $('loginStateSingle');
  const loginStateHelp = $('loginStateHelp');
  const loginStateWarning = $('loginStateWarning');
  const loginStateEmpty = $('loginStateEmpty');
  const loginStateEmptyText = $('loginStateEmptyText');
  const loginStateConfigLink = $('loginStateConfigLink');
  const saveButtons = Array.prototype.slice.call(document.querySelectorAll('[data-act="save"]'));
  const runButtons = Array.prototype.slice.call(document.querySelectorAll('[data-act="run"]'));

  const state = {
    data: null,
    meta: {
      set: {},
      last_run: null,
      dependency: null,
      dependencyChain: [],
      dependsOnCaseId: null,
      dependencyMissingId: null,
      loginState: null
    },
    caseOptions: [],
    optionsLoaded: false,
    optionsFailed: false,
    chainSeq: 0,
    cycleBlocked: false,
    loginStates: [],
    loginStatesLoaded: false,
    loginStatesFailed: false,
    loginStatesLoading: false,
    loginStatesSeq: 0,
    loginStatesTimer: null,
    snapshot: '',
    saveBusy: false,
    runBusy: false,
    leaving: false,
    deleting: false
  };

  /* ---------------- 状态 ---------------- */

  function serialize() {
    return JSON.stringify(state.data);
  }

  function isDirty() {
    return Boolean(state.data) && serialize() !== state.snapshot;
  }

  function resolveAddress() {
    if (!state.data) return '';
    const own = (state.data.url || '').trim();
    if (own) return own;
    return String((state.meta.set && state.meta.set.url) || '').trim();
  }

  function dependencyName(id) {
    if (!id) return '';
    const option = (state.caseOptions || []).find((item) => String(item.id) === String(id));
    if (option) return option.name || '依赖用例';
    const dependency = state.meta.dependency;
    if (dependency && String(dependency.case_id) === String(id)) {
      return dependency.name || '依赖用例';
    }
    return '依赖用例';
  }

  function dependencyMissing() {
    if (!state.data || !state.data.dependsOnCaseId) return false;
    const missingId = state.meta.dependencyMissingId;
    return Boolean(missingId) && String(state.data.dependsOnCaseId) === String(missingId);
  }

  function updateRunAvailability() {
    if (!state.data) {
      runButtons.forEach((btn) => { btn.disabled = true; });
      return;
    }
    const address = resolveAddress();
    const depId = state.data.dependsOnCaseId;
    const hasDependency = Boolean(depId);
    const disabled = !address || hasDependency || state.runBusy || state.saveBusy;

    runButtons.forEach((btn) => {
      btn.disabled = disabled;
      if (hasDependency) btn.title = '依赖「' + dependencyName(depId) + '」，请到用例集批量执行';
      else btn.title = address ? '' : '先填被测地址';
    });

    $('runHint').hidden = Boolean(address) || hasDependency;
    depRunHint.hidden = !hasDependency;
    if (hasDependency) {
      const setId = state.meta.set && state.meta.set.id ? state.meta.set.id : '';
      depRunHint.innerHTML = '依赖「' + esc(dependencyName(depId)) + '」，请到 ' +
        '<a href="/sets?runCase=' + encodeURIComponent(caseId) +
        (setId ? '&setId=' + encodeURIComponent(setId) : '') +
        '">用例集批量执行</a>';
    }
    $('footNote').classList.toggle('is-warn', !address || hasDependency);
  }

  function refreshDirty() {
    if (!state.data) return;
    const dirty = isDirty();
    saveState.classList.toggle('dirty', dirty);
    saveState.innerHTML = '<span class="dot"></span>' + (dirty ? '未保存' : '已保存');
    saveButtons.forEach((btn) => {
      btn.disabled = !dirty || state.saveBusy || state.runBusy;
    });
    updateRunAvailability();
  }

  /* ---------------- 渲染 ---------------- */

  function currentName() {
    return (state.data && state.data.name ? state.data.name : '').trim() || '未命名用例';
  }

  function updateCrumbName() {
    const crumbCase = $('crumbCase');
    if (crumbCase) crumbCase.textContent = currentName();
  }

  function renderCrumbs() {
    const set = state.meta.set || {};
    const setName = set.name || '用例集';
    const setCrumb = set.id
      ? '<a href="/sets/' + encodeURIComponent(set.id) + '">' + esc(setName) + '</a>'
      : '<span>' + esc(setName) + '</span>';
    $('editorCrumbs').innerHTML =
      '<a href="/home">首页</a><span class="sep">/</span>' +
      '<a href="/sets">用例集管理</a><span class="sep">/</span>' +
      setCrumb +
      '<span class="sep">/</span>' +
      '<span class="current" id="crumbCase">' + esc(currentName()) + '</span>';
  }

  function renderInherit() {
    const setUrl = String((state.meta.set && state.meta.set.url) || '').trim();
    const helper = $('inheritUrl');
    if (setUrl) {
      helper.textContent = '留空则使用用例集地址：' + setUrl;
      helper.classList.remove('is-warn');
    } else if (!(state.data.url || '').trim()) {
      helper.textContent = '这个用例集还没填地址，运行前记得补上。';
      helper.classList.add('is-warn');
    } else {
      helper.textContent = '将使用上面填写的被测地址。';
      helper.classList.remove('is-warn');
    }
  }

  /* ---------------- 前置条件 / 依赖用例 ---------------- */

  function updatePreconditionCount() {
    const length = (preconditionInput.value || '').length;
    preconditionCount.textContent = String(length);
    preconditionCount.classList.toggle('is-warn', length > 300);
  }

  function renderPrecondition() {
    preconditionInput.value = (state.data && state.data.precondition) || '';
    updatePreconditionCount();
  }

  function dependencyOptionLabel(item) {
    const steps = item.step_count === null || item.step_count === undefined
      ? 0
      : Number(item.step_count) || 0;
    const lastStatus = item.last_run && item.last_run.status ? item.last_run.status : '';
    const lastText = lastStatus ? '上次' + App.statusLabel(lastStatus) : '未运行';
    return (item.name || '未命名用例') + '（' + steps + ' 步 · ' + lastText + '）';
  }

  function renderDependencySelect() {
    if (!state.data) return;
    const current = state.data.dependsOnCaseId;
    const options = ['<option value="">不依赖其他用例</option>'];
    const cases = state.caseOptions || [];
    let found = false;

    cases.forEach((item) => {
      if (String(item.id) === String(caseId)) return;
      if (String(item.id) === String(current)) found = true;
      options.push('<option value="' + esc(String(item.id)) + '">' + esc(dependencyOptionLabel(item)) + '</option>');
    });

    if (current && !found) {
      const dependency = state.meta.dependency || {};
      const name = dependency.name || '原依赖用例';
      const stepCount = dependency.step_count === null || dependency.step_count === undefined
        ? 0
        : Number(dependency.step_count) || 0;
      const lastStatus = dependency.last_run && dependency.last_run.status ? dependency.last_run.status : '';
      const suffix = dependencyMissing()
        ? '（原依赖用例已删除）'
        : '（' + stepCount + ' 步 · ' + (lastStatus ? '上次' + App.statusLabel(lastStatus) : '未运行') + '）';
      options.push('<option value="' + esc(String(current)) + '">' + esc(name + suffix) + '</option>');
    }

    dependencySelect.innerHTML = options.join('');
    dependencySelect.value = current ? String(current) : '';
  }

  function renderDependencyState() {
    if (!state.data) return;
    const depId = state.data.dependsOnCaseId;
    const missing = dependencyMissing();
    const hasDependency = Boolean(depId);

    dependencySelect.value = depId ? String(depId) : '';
    dependencySelect.classList.toggle('invalid', missing);

    if (missing) {
      dependencyError.textContent = '原依赖用例已删除，请改选或取消依赖后再保存。';
      dependencyError.classList.add('show');
    } else if (!state.cycleBlocked) {
      dependencyError.textContent = '';
      dependencyError.classList.remove('show');
    }

    if (state.optionsFailed) {
      dependencyHelp.textContent = '用例列表没读出来，暂时不能换依赖，刷新页面试试。';
      dependencyHelp.classList.add('is-warn');
    } else if (hasDependency) {
      dependencyHelp.textContent = missing
        ? '原来依赖的用例已经被删除了。换一个依赖，或取消依赖后再保存。'
        : '执行时会要求它在本批次里先跑成功；带依赖的用例不能单独运行，请到用例集批量执行。';
      dependencyHelp.classList.add('is-warn');
    } else {
      dependencyHelp.textContent = '执行时会要求它在本批次里先跑成功。';
      dependencyHelp.classList.remove('is-warn');
    }

    updateRunAvailability();
    refreshDependencyChain();
  }

  async function refreshDependencyChain() {
    const seq = ++state.chainSeq;
    const depId = state.data ? state.data.dependsOnCaseId : null;
    state.cycleBlocked = false;

    if (!depId) {
      dependencyChainEl.hidden = true;
      dependencyChainEl.innerHTML = '';
      return;
    }

    let chain = null;
    const savedChain = state.meta.dependencyChain || [];
    if (savedChain.length && String(state.meta.dependsOnCaseId) === String(depId)) {
      chain = savedChain.slice();
    } else {
      chain = [{ case_id: depId, name: dependencyName(depId) }];
      try {
        const data = await App.api('/api/cases/' + encodeURIComponent(depId));
        if (seq !== state.chainSeq) return;
        const tail = data && Array.isArray(data.dependency_chain) ? data.dependency_chain : [];
        chain = chain.concat(tail);
      } catch (error) {
        // 依赖可能已删除，保留直接依赖，交给保存校验拦
      }
    }
    if (seq !== state.chainSeq) return;

    const cycle = chain.some((node) => String(node.case_id) === String(caseId));
    const missing = dependencyMissing();
    state.cycleBlocked = cycle;

    let html = '<span class="dependency-chain-label">依赖链</span><span class="chain-nodes">';
    html += chain.map((node) => (
      '<span class="chain-node' + (missing ? ' is-warn' : '') + '">' + esc(node.name || '依赖用例') + '</span>'
    )).join('<span class="chain-arrow" aria-hidden="true">→</span>');
    if (cycle) {
      html += '<span class="chain-arrow" aria-hidden="true">→</span>' +
        '<span class="chain-node is-cycle">' + esc(currentName()) + '</span>';
    }
    html += '</span>';

    dependencyChainEl.innerHTML = html;
    dependencyChainEl.hidden = false;

    if (cycle) {
      dependencyError.textContent = '依赖会形成循环，换一个用例吧。';
      dependencyError.classList.add('show');
    } else if (!missing) {
      dependencyError.textContent = '';
      dependencyError.classList.remove('show');
    }
    updateRunAvailability();
  }

  async function loadDependencyOptions() {
    const setId = state.meta.set && state.meta.set.id;
    if (!setId) {
      state.caseOptions = [];
      state.optionsLoaded = true;
      state.optionsFailed = false;
      renderDependencySelect();
      renderDependencyState();
      return;
    }

    try {
      const data = await App.api('/api/sets/' + encodeURIComponent(setId) + '/cases');
      state.caseOptions = (data && Array.isArray(data.cases) ? data.cases : [])
        .filter((item) => String(item.id) !== String(caseId));
      state.optionsLoaded = true;
      state.optionsFailed = false;

      // 列表里找不到已保存的依赖，说明它已经被删了
      if (state.data.dependsOnCaseId) {
        const found = state.caseOptions.some(
          (item) => String(item.id) === String(state.data.dependsOnCaseId)
        );
        if (!found) {
          state.meta.dependencyMissingId = state.data.dependsOnCaseId;
        } else if (String(state.meta.dependencyMissingId) === String(state.data.dependsOnCaseId)) {
          state.meta.dependencyMissingId = null;
        }
      }

      renderDependencySelect();
      renderDependencyState();
    } catch (error) {
      if (error.status === 401) return;
      state.caseOptions = [];
      state.optionsLoaded = false;
      state.optionsFailed = true;
      renderDependencySelect();
      renderDependencyState();
    }
  }

  /* ---------------- 使用登录态 ---------------- */

  function loginStateConfigHref() {
    return '/login-state?returnTo=' + encodeURIComponent('/editor/' + caseId);
  }

  function loginStateConfigLinkHTML() {
    return '<a href="' + esc(loginStateConfigHref()) + '">去配置登录态</a>';
  }

  function selectedLoginState() {
    const id = state.data && state.data.loginStateId;
    if (!id) return null;
    const found = state.loginStates.find((item) => String(item.id) === String(id));
    if (found) return found;
    const saved = state.meta.loginState;
    if (saved && String(saved.id) === String(id)) return saved;
    return null;
  }

  function loginStateMissing() {
    if (!state.data || !state.data.loginStateId) return false;
    const id = state.data.loginStateId;
    if (state.loginStatesLoaded) {
      return !state.loginStates.some((item) => String(item.id) === String(id));
    }
    const saved = state.meta.loginState;
    return Boolean(saved && String(saved.id) === String(id) && saved.exists === false);
  }

  function renderLoginStates() {
    if (!state.data) return;

    const id = state.data.loginStateId;
    const inUse = Boolean(id);
    const item = selectedLoginState();
    const missing = loginStateMissing();

    useLoginState.checked = inUse;
    useLoginState.disabled = state.loginStatesLoading && !state.loginStatesLoaded;
    loginStateBody.hidden = !inUse;
    loginStateConfigLink.href = loginStateConfigHref();

    if (!inUse) {
      loginStateBody.hidden = true;
      const showEmpty = !state.loginStatesLoading && state.loginStates.length === 0;
      loginStateEmpty.hidden = !showEmpty;
      if (showEmpty) {
        loginStateEmptyText.textContent = state.loginStatesFailed
          ? '登录态列表没读出来，暂时不能开启。'
          : '还没有保存登录态，开启前先去配置。';
      }
      return;
    }

    loginStateEmpty.hidden = true;

    const items = state.loginStates.slice();
    const showSelect = items.length > 1 || (missing && items.length >= 1);
    loginStateSelectWrap.hidden = !showSelect;
    loginStateSingle.hidden = showSelect;

    if (showSelect) {
      const options = [];
      if (missing) {
        const name = (item && item.name) || state.meta.loginState && state.meta.loginState.name || '原登录态';
        options.push(
          '<option value="' + esc(String(id)) + '" selected disabled>' +
            esc(name + '（已删除）') +
          '</option>'
        );
      }
      items.forEach((entry) => {
        const suffix = entry.is_default ? '（默认）' : '';
        const mismatch = entry.compatible === false ? ' · 地址不匹配' : '';
        options.push(
          '<option value="' + esc(String(entry.id)) + '">' +
            esc((entry.name || '未命名登录态') + suffix + mismatch) +
          '</option>'
        );
      });
      loginStateSelect.innerHTML = options.join('');
      loginStateSelect.value = String(id);
    } else {
      const entry = item || items[0] || null;
      if (entry) {
        const name = entry.name || '未命名登录态';
        const badges = (entry.is_default ? '<span class="badge is-pass">默认</span>' : '') +
          (missing ? '<span class="badge is-blocked">已删除</span>' : '');
        loginStateSingle.innerHTML =
          '<span class="login-state-name' + (missing ? ' is-warn' : '') + '">' +
            esc(name) + '</span>' + badges;
      } else {
        loginStateSingle.innerHTML = '<span class="login-state-name is-warn">没有可用的登录态</span>';
      }
    }

    let warningHTML = '';
    let warningClass = '';
    if (missing) {
      warningHTML = '<strong>原登录态已删除，请重新选择。</strong> ' + loginStateConfigLinkHTML();
      warningClass = 'is-error';
    } else if (item && item.compatible === false) {
      warningHTML = '<strong>登录态与用例地址不匹配。</strong>' +
        (item.reason ? ' ' + esc(item.reason) : '') + ' ' + loginStateConfigLinkHTML();
      warningClass = 'is-error';
    } else if (item && item.status && item.status !== 'ready') {
      warningHTML = '<strong>这套登录态还没有保存完成。</strong>重新登录并保存一次再试。 ' +
        loginStateConfigLinkHTML();
      warningClass = 'is-error';
    } else if (item && item.warning) {
      warningHTML = esc(item.warning) + ' ' + loginStateConfigLinkHTML();
      warningClass = 'is-warn';
    } else if (state.loginStatesFailed) {
      warningHTML = '登录态列表没读出来，地址兼容性暂时无法判断。 ' + loginStateConfigLinkHTML();
      warningClass = 'is-warn';
    }

    loginStateWarning.hidden = !warningHTML;
    loginStateWarning.className = 'login-state-warning' + (warningClass ? ' ' + warningClass : '');
    loginStateWarning.innerHTML = warningHTML;

    loginStateHelp.textContent = resolveAddress()
      ? '执行前自动注入 Cookie / localStorage。'
      : '填好被测地址后会自动判断登录态是否匹配；执行前自动注入 Cookie / localStorage。';
  }

  async function loadLoginStates() {
    if (!state.data) return;
    const seq = ++state.loginStatesSeq;
    state.loginStatesLoading = true;
    renderLoginStates();

    const address = resolveAddress();
    const validAddress = /^https?:\/\/\S+/i.test(address);
    const path = '/api/login-states' + (validAddress ? '?url=' + encodeURIComponent(address) : '');

    try {
      const data = await App.api(path);
      if (seq !== state.loginStatesSeq) return;
      state.loginStates = data && Array.isArray(data.items) ? data.items : [];
      state.loginStatesLoaded = true;
      state.loginStatesFailed = false;
      state.loginStatesLoading = false;
      renderLoginStates();
    } catch (error) {
      if (seq !== state.loginStatesSeq) return;
      state.loginStatesLoading = false;
      if (error.status === 401) return;
      state.loginStatesFailed = true;
      renderLoginStates();
    }
  }

  function scheduleLoginStatesReload() {
    clearTimeout(state.loginStatesTimer);
    if (!state.data) return;
    state.loginStatesTimer = setTimeout(loadLoginStates, 400);
  }

  function autoGrow(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = Math.max(44, textarea.scrollHeight) + 'px';
  }

  function renderSteps() {
    const steps = state.data.steps;
    $('stepCount').textContent = steps.length + ' 步';

    stepList.innerHTML = steps.map((step, index) => (
      '<div class="step-card" data-step-index="' + index + '">' +
        '<div class="step-side">' +
          '<button class="step-num" type="button" data-step-handle' +
            ' aria-label="第 ' + (index + 1) + ' 步，长按拖动排序，或用 Alt 加上下方向键移动"' +
            ' title="长按拖动排序">' + (index + 1) + '</button>' +
        '</div>' +
        '<div class="step-fields">' +
          '<div class="step-field">' +
            '<label for="step-desc-' + index + '">步骤</label>' +
            '<textarea id="step-desc-' + index + '" rows="1" data-step-field="desc" ' +
              'placeholder="这一步做什么">' + esc(step.desc) + '</textarea>' +
          '</div>' +
          '<div class="step-field">' +
            '<label for="step-expect-' + index + '">预期</label>' +
            '<textarea id="step-expect-' + index + '" rows="1" data-step-field="expect" ' +
              'placeholder="做完应该看到什么">' + esc(step.expect) + '</textarea>' +
          '</div>' +
        '</div>' +
        '<button class="step-delete" type="button" data-step-act="del" aria-label="删除第 ' + (index + 1) + ' 步" title="删除这一步">' +
          App.icon('trash', 15) +
        '</button>' +
      '</div>'
    )).join('');

    requestAnimationFrame(() => {
      Array.prototype.forEach.call(stepList.querySelectorAll('textarea'), autoGrow);
    });
  }

  function renderAll() {
    titleInput.value = state.data.name;
    urlInput.value = state.data.url;
    titleInput.classList.remove('invalid');
    urlInput.classList.remove('invalid');
    document.title = currentName() + ' · 轻测';
    renderCrumbs();
    renderInherit();
    renderPrecondition();
    renderDependencySelect();
    renderDependencyState();
    renderLoginStates();
    renderSteps();
    refreshDirty();
  }

  /* ---------------- 加载 ---------------- */

  async function load() {
    editorSkeleton.hidden = false;
    editorBody.hidden = true;
    App.hideError(editorError);

    try {
      const data = await App.api('/api/cases/' + encodeURIComponent(caseId));
      const rawDependencyId = data && data.depends_on_case_id;
      const dependencyId = rawDependencyId === null || rawDependencyId === undefined || rawDependencyId === ''
        ? null
        : (isNaN(Number(rawDependencyId)) ? null : Number(rawDependencyId));
      const dependency = (data && data.dependency) || null;
      const rawLoginStateId = data && data.login_state_id;
      const loginStateId = rawLoginStateId === null || rawLoginStateId === undefined || rawLoginStateId === ''
        ? null
        : (isNaN(Number(rawLoginStateId)) ? null : Number(rawLoginStateId));

      state.meta = {
        set: (data && data.set) || {},
        last_run: (data && data.last_run) || null,
        dependency: dependency,
        dependencyChain: data && Array.isArray(data.dependency_chain) ? data.dependency_chain : [],
        dependsOnCaseId: dependencyId,
        dependencyMissingId: dependency && dependency.exists === false ? dependencyId : null,
        loginState: (data && data.login_state) || null
      };
      state.data = {
        name: (data && data.name) || '',
        url: (data && data.url) || '',
        precondition: (data && data.precondition) || '',
        dependsOnCaseId: dependencyId,
        loginStateId: loginStateId,
        steps: data && Array.isArray(data.steps)
          ? data.steps.map((step) => ({ desc: (step && step.desc) || '', expect: (step && step.expect) || '' }))
          : []
      };
      state.caseOptions = [];
      state.optionsLoaded = false;
      state.optionsFailed = false;
      state.cycleBlocked = false;
      state.loginStates = [];
      state.loginStatesLoaded = false;
      state.loginStatesFailed = false;
      state.loginStatesLoading = true;
      state.loginStatesSeq += 1;
      clearTimeout(state.loginStatesTimer);
      state.snapshot = serialize();

      renderAll();
      editorSkeleton.hidden = true;
      editorBody.hidden = false;
      $('deleteCaseBtn').disabled = false;
      loadDependencyOptions();
      loadLoginStates();
      loadRecentRun();
    } catch (error) {
      editorSkeleton.hidden = true;
      if (error.status === 401) return;
      if (error.status === 404) {
        App.showError(editorError, '没有找到这条用例，它可能已经被删了。', {
          linkHref: '/sets',
          linkLabel: '回用例集列表'
        });
      } else {
        App.showError(editorError, error.detail || error.message, {
          actionLabel: '重新加载',
          onAction: load
        });
      }
    }
  }

  /* ---------------- 最近运行条（接口可选，失败静默隐藏） ---------------- */

  function resultStatus(run) {
    if (!run) return 'queued';
    if (run.status === 'done') {
      const summary = run.summary || {};
      if (summary.fail > 0) return 'fail';
      if (summary.blocked > 0) return 'blocked';
      return 'pass';
    }
    return run.status || 'queued';
  }

  function renderLastRun(run) {
    const bar = $('lastRunBar');
    const summary = run.summary || null;
    const when = run.created_at || run.finished_at;
    const partsText = summary
      ? '通过 ' + (summary.pass || 0) + ' · 失败 ' + (summary.fail || 0) + ' · 阻断 ' + (summary.blocked || 0)
      : '';
    bar.innerHTML =
      App.statusBadge(resultStatus(run), { lg: true }) +
      '<span class="lr-text">最近运行' + (when ? ' · ' + esc(App.formatRelative(when)) : '') + '</span>' +
      (partsText ? '<span class="lr-sum">' + esc(partsText) + '</span>' : '') +
      '<a class="lr-link" href="/runs/' + encodeURIComponent(run.id) + '">查看' + App.icon('chev', 15) + '</a>';
    bar.hidden = false;
  }

  async function loadRecentRun() {
    const bar = $('lastRunBar');
    try {
      const data = await App.api('/api/cases/' + encodeURIComponent(caseId) + '/runs?limit=1');
      let run = null;
      if (Array.isArray(data)) run = data[0] || null;
      else if (data && Array.isArray(data.runs)) run = data.runs[0] || null;
      else if (data && data.id) run = data;
      if (!run || !run.id) {
        bar.hidden = true;
        return;
      }
      renderLastRun(run);
    } catch (error) {
      // 接口可能暂未实现：404 或任何失败都静默隐藏
      bar.hidden = true;
    }
  }

  /* ---------------- 步骤交互 ---------------- */

  stepList.addEventListener('input', (event) => {
    const field = event.target.closest('[data-step-field]');
    if (!field || !state.data) return;
    const card = field.closest('[data-step-index]');
    const index = Number(card.dataset.stepIndex);
    const step = state.data.steps[index];
    if (!step) return;
    step[field.dataset.stepField] = field.value;
    field.classList.remove('invalid');
    autoGrow(field);
    refreshDirty();
  });

  stepList.addEventListener('click', (event) => {
    const action = event.target.closest('[data-step-act]');
    if (!action || !state.data) return;
    const card = action.closest('[data-step-index]');
    const index = Number(card.dataset.stepIndex);
    const steps = state.data.steps;
    const act = action.dataset.stepAct;

    if (act === 'del') {
      const removed = steps.splice(index, 1)[0];
      renderSteps();
      refreshDirty();
      App.toast('已删除第 ' + (index + 1) + ' 步。', {
        actionLabel: '撤销',
        duration: 5000,
        onAction: function () {
          if (!state.data) return;
          state.data.steps.splice(index, 0, removed);
          renderSteps();
          refreshDirty();
          App.toast('已恢复。');
        }
      });
    }
  });

  /* ---------------- 长按序号拖动排序 ---------------- */

  const dragState = {
    timer: null,
    active: false,
    card: null,
    from: -1,
    target: -1,
    pointerId: null,
    startX: 0,
    startY: 0,
    lastY: 0,
    offsetY: 0,
    ghostLeft: 0,
    ghost: null,
    line: null
  };

  function removeDragArtifacts() {
    clearTimeout(dragState.timer);
    dragState.timer = null;

    if (dragState.ghost) {
      dragState.ghost.remove();
      dragState.ghost = null;
    }
    if (dragState.line) {
      dragState.line.remove();
      dragState.line = null;
    }
    if (dragState.card) {
      dragState.card.classList.remove('is-dragging');
    }
    document.body.classList.remove('is-step-dragging');

    document.removeEventListener('pointermove', onDragMove);
    document.removeEventListener('pointerup', onDragEnd);
    document.removeEventListener('pointercancel', onDragCancel);
    document.removeEventListener('keydown', onDragKey, true);
    window.removeEventListener('scroll', onDragScroll);

    dragState.active = false;
    dragState.card = null;
    dragState.from = -1;
    dragState.target = -1;
    dragState.pointerId = null;
  }

  function updateDragTarget(clientY) {
    const line = dragState.line;
    const card = dragState.card;
    if (!line || !card) return;

    const others = Array.prototype.filter.call(
      stepList.querySelectorAll('.step-card'),
      (item) => item !== card
    );

    let index = others.length;
    let ref = null;
    for (let i = 0; i < others.length; i += 1) {
      const rect = others[i].getBoundingClientRect();
      if (clientY < rect.top + rect.height / 2) {
        index = i;
        ref = others[i];
        break;
      }
    }
    dragState.target = index;

    const listRect = stepList.getBoundingClientRect();
    const ghostRect = dragState.ghost ? dragState.ghost.getBoundingClientRect() : null;
    line.style.width = (ghostRect ? ghostRect.width : listRect.width) + 'px';
    line.style.left = listRect.left + 'px';

    if (ref) {
      line.style.top = ref.getBoundingClientRect().top - 7 + 'px';
    } else {
      const last = others[others.length - 1];
      line.style.top = (last ? last.getBoundingClientRect().bottom + 4 : listRect.top + 4) + 'px';
    }
  }

  function beginDrag(clientX, clientY) {
    const card = dragState.card;
    if (!card || !state.data) {
      removeDragArtifacts();
      return;
    }

    const rect = card.getBoundingClientRect();
    dragState.active = true;
    dragState.offsetY = clientY - rect.top;
    dragState.ghostLeft = rect.left;
    dragState.lastY = clientY;

    card.classList.add('is-dragging');
    document.body.classList.add('is-step-dragging');

    const ghost = card.cloneNode(true);
    ghost.classList.remove('is-dragging');
    ghost.classList.add('step-ghost');
    ghost.style.width = rect.width + 'px';
    ghost.style.left = rect.left + 'px';
    ghost.style.top = clientY - dragState.offsetY + 'px';

    const deleteButton = ghost.querySelector('.step-delete');
    if (deleteButton) deleteButton.remove();

    const sourceFields = card.querySelectorAll('textarea');
    Array.prototype.forEach.call(ghost.querySelectorAll('textarea'), (field, index) => {
      const source = sourceFields[index];
      if (source) {
        field.value = source.value;
        field.style.height = source.style.height;
      }
      field.readOnly = true;
      field.tabIndex = -1;
    });

    document.body.appendChild(ghost);
    dragState.ghost = ghost;

    const line = document.createElement('div');
    line.className = 'step-drop-line';
    document.body.appendChild(line);
    dragState.line = line;

    updateDragTarget(clientY);
  }

  function onDragMove(event) {
    if (!dragState.card) return;

    if (!dragState.active) {
      if (!dragState.timer) return;
      // 长按还没到时间就移动了，当作普通操作，取消拖动
      if (
        Math.abs(event.clientX - dragState.startX) > 7 ||
        Math.abs(event.clientY - dragState.startY) > 7
      ) {
        removeDragArtifacts();
      }
      return;
    }

    if (dragState.pointerId !== null && event.pointerId !== dragState.pointerId) return;

    event.preventDefault();
    dragState.lastY = event.clientY;

    if (dragState.ghost) {
      dragState.ghost.style.left = dragState.ghostLeft + 'px';
      dragState.ghost.style.top = event.clientY - dragState.offsetY + 'px';
    }

    // 拖到视口上下边缘时自动滚动，长列表也能拖
    const edge = 80;
    if (event.clientY < edge) window.scrollBy(0, -12);
    else if (event.clientY > window.innerHeight - edge) window.scrollBy(0, 12);

    updateDragTarget(event.clientY);
  }

  function onDragEnd(event) {
    if (!dragState.active) {
      removeDragArtifacts();
      return;
    }
    if (dragState.pointerId !== null && event.pointerId !== dragState.pointerId) return;

    const from = dragState.from;
    const target = dragState.target;
    removeDragArtifacts();

    if (!state.data || from < 0 || target < 0 || from === target) return;

    const steps = state.data.steps;
    const moved = steps.splice(from, 1)[0];
    steps.splice(target, 0, moved);

    const scrollY = window.scrollY;
    renderSteps();
    refreshDirty();

    requestAnimationFrame(() => {
      window.scrollTo(0, scrollY);
      const handle = stepList.querySelector(
        '[data-step-index="' + target + '"] [data-step-handle]'
      );
      if (handle) handle.focus();
    });
  }

  function onDragCancel() {
    removeDragArtifacts();
  }

  function onDragKey(event) {
    if (event.key === 'Escape' && (dragState.active || dragState.timer)) {
      event.preventDefault();
      removeDragArtifacts();
    }
  }

  function onDragScroll() {
    if (dragState.active) updateDragTarget(dragState.lastY);
  }

  stepList.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    const handle = event.target.closest('[data-step-handle]');
    if (!handle || !state.data || state.data.steps.length < 2) return;
    if (dragState.timer || dragState.active) return;

    const card = handle.closest('.step-card');
    if (!card) return;

    dragState.card = card;
    dragState.from = Number(card.dataset.stepIndex);
    dragState.startX = event.clientX;
    dragState.startY = event.clientY;
    dragState.pointerId = event.pointerId;

    handle.focus();
    try {
      handle.setPointerCapture(event.pointerId);
    } catch (error) {
      /* 某些浏览器不支持捕获，不影响 document 监听 */
    }

    const delay = event.pointerType === 'touch' ? 280 : 180;
    dragState.timer = setTimeout(() => {
      dragState.timer = null;
      beginDrag(dragState.startX, dragState.startY);
    }, delay);

    document.addEventListener('pointermove', onDragMove, { passive: false });
    document.addEventListener('pointerup', onDragEnd);
    document.addEventListener('pointercancel', onDragCancel);
    document.addEventListener('keydown', onDragKey, true);
    window.addEventListener('scroll', onDragScroll, { passive: true });
  });

  // 键盘替代方案：焦点在序号上时 Alt + 上下键移动
  stepList.addEventListener('keydown', (event) => {
    const handle = event.target.closest('[data-step-handle]');
    if (!handle || !event.altKey || !state.data) return;

    const card = handle.closest('.step-card');
    if (!card) return;
    const steps = state.data.steps;
    const from = Number(card.dataset.stepIndex);
    let target = from;

    if (event.key === 'ArrowUp') target = from - 1;
    else if (event.key === 'ArrowDown') target = from + 1;
    else return;

    if (target < 0 || target >= steps.length) return;
    event.preventDefault();

    const moved = steps.splice(from, 1)[0];
    steps.splice(target, 0, moved);

    const scrollY = window.scrollY;
    renderSteps();
    refreshDirty();

    requestAnimationFrame(() => {
      window.scrollTo(0, scrollY);
      const next = stepList.querySelector(
        '[data-step-index="' + target + '"] [data-step-handle]'
      );
      if (next) next.focus();
    });
  });

  $('addStep').addEventListener('click', () => {
    if (!state.data) return;
    state.data.steps.push({ desc: '', expect: '' });
    renderSteps();
    refreshDirty();
    const cards = stepList.querySelectorAll('.step-card');
    const last = cards[cards.length - 1];
    if (!last) return;
    last.classList.add('pulse');
    last.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const desc = last.querySelector('[data-step-field="desc"]');
    if (desc) setTimeout(() => desc.focus(), 180);
  });

  /* ---------------- 输入 ---------------- */

  titleInput.addEventListener('input', () => {
    if (!state.data) return;
    state.data.name = titleInput.value;
    titleInput.classList.remove('invalid');
    updateCrumbName();
    refreshDirty();
  });

  urlInput.addEventListener('input', () => {
    if (!state.data) return;
    state.data.url = urlInput.value;
    urlInput.classList.remove('invalid');
    renderInherit();
    refreshDirty();
    scheduleLoginStatesReload();
  });

  useLoginState.addEventListener('change', () => {
    if (!state.data) return;

    if (!useLoginState.checked) {
      state.data.loginStateId = null;
      renderLoginStates();
      refreshDirty();
      return;
    }

    if (state.loginStatesLoading && !state.loginStatesLoaded) {
      useLoginState.checked = false;
      App.toast('正在读取登录态，稍等一下');
      return;
    }

    const available = state.loginStates.length
      ? state.loginStates
      : (!state.loginStatesLoaded && state.meta.loginState && state.meta.loginState.exists !== false
        ? [state.meta.loginState]
        : []);

    if (!available.length) {
      useLoginState.checked = false;
      renderLoginStates();
      App.toast('还没有保存登录态，先去配置一套');
      return;
    }

    let selected = null;
    if (state.data.loginStateId) {
      selected = available.find((item) => String(item.id) === String(state.data.loginStateId)) || null;
    }
    if (!selected) {
      selected = available.find((item) => item.is_default) || available[0];
    }

    state.data.loginStateId = Number(selected.id);
    renderLoginStates();
    refreshDirty();
  });

  loginStateSelect.addEventListener('change', () => {
    if (!state.data) return;
    const value = loginStateSelect.value;
    const numberValue = value ? Number(value) : null;
    state.data.loginStateId = value && !isNaN(numberValue) ? numberValue : null;
    renderLoginStates();
    refreshDirty();
  });

  preconditionInput.addEventListener('input', () => {
    if (!state.data) return;
    state.data.precondition = preconditionInput.value;
    updatePreconditionCount();
    refreshDirty();
  });

  dependencySelect.addEventListener('change', () => {
    if (!state.data) return;
    const value = dependencySelect.value;
    const numberValue = value ? Number(value) : null;
    state.data.dependsOnCaseId = value && !isNaN(numberValue) ? numberValue : null;
    state.cycleBlocked = false;
    state.chainSeq += 1;
    dependencySelect.classList.remove('invalid');
    dependencyError.classList.remove('show');
    dependencyError.textContent = '';
    renderDependencyState();
    refreshDirty();
  });

  /* ---------------- 保存 ---------------- */

  async function saveCase() {
    if (!state.data || state.saveBusy || state.runBusy) return false;

    const name = state.data.name.trim();
    if (!name) {
      titleInput.classList.add('invalid');
      titleInput.focus();
      App.toast('先给用例起个名字。');
      return false;
    }

    const steps = state.data.steps;
    const badIndex = steps.findIndex((step) => !String(step.desc || '').trim());
    if (badIndex >= 0) {
      const card = stepList.querySelector('[data-step-index="' + badIndex + '"]');
      const field = card ? card.querySelector('[data-step-field="desc"]') : null;
      if (field) {
        field.classList.add('invalid');
        field.focus();
        card.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      App.toast('第 ' + (badIndex + 1) + ' 步还没写步骤。');
      return false;
    }

    const url = (state.data.url || '').trim();
    if (url && !/^https?:\/\/\S+/i.test(url)) {
      urlInput.classList.add('invalid');
      urlInput.focus();
      App.toast('被测地址要以 http:// 或 https:// 开头。');
      return false;
    }

    if (steps.length > 50) {
      App.toast('一条用例最多 50 步。');
      return false;
    }

    const precondition = String(state.data.precondition || '').trim();
    if (precondition.length > 300) {
      App.toast('前置条件最多 300 字。');
      preconditionInput.focus();
      return false;
    }

    const dependencyId = state.data.dependsOnCaseId ? Number(state.data.dependsOnCaseId) : null;
    if (dependencyId && String(dependencyId) === String(caseId)) {
      dependencyError.textContent = '不能依赖自己，换一个用例吧。';
      dependencyError.classList.add('show');
      dependencySelect.focus();
      App.toast('不能依赖自己，换一个用例吧。');
      return false;
    }
    if (dependencyId && dependencyMissing()) {
      dependencyError.textContent = '原依赖用例已删除，请改选或取消依赖后再保存。';
      dependencyError.classList.add('show');
      dependencySelect.focus();
      App.toast('原依赖用例已删除，请改选或取消依赖后再保存。');
      return false;
    }
    if (dependencyId && state.cycleBlocked) {
      dependencyError.textContent = '依赖会形成循环，换一个用例吧。';
      dependencyError.classList.add('show');
      dependencySelect.focus();
      App.toast('依赖会形成循环，换一个用例吧。');
      return false;
    }

    const loginStateId = state.data.loginStateId ? Number(state.data.loginStateId) : null;
    if (loginStateId) {
      if (!resolveAddress()) {
        App.toast('开启登录态前，请先填写用例地址或用例集地址');
        urlInput.focus();
        return false;
      }
      if (loginStateMissing()) {
        renderLoginStates();
        App.toast('原登录态已删除，请重新选择');
        useLoginState.focus();
        return false;
      }
      const loginState = selectedLoginState();
      if (loginState && loginState.status && loginState.status !== 'ready') {
        App.toast('这套登录态还没有保存完成，重新登录后再保存');
        useLoginState.focus();
        return false;
      }
      if (loginState && loginState.compatible === false) {
        renderLoginStates();
        App.toast('登录态与用例地址不匹配，请换一个登录态或调整地址');
        useLoginState.focus();
        return false;
      }
    }

    state.saveBusy = true;
    App.hideError(editorError);
    saveButtons.forEach((btn) => App.setBusy(btn, true, '正在保存…'));
    updateRunAvailability();

    try {
      const payload = {
        name: name,
        url: url,
        precondition: precondition,
        depends_on_case_id: dependencyId,
        login_state_id: loginStateId,
        steps: steps.map((step) => ({
          desc: String(step.desc || '').trim(),
          expect: String(step.expect || '').trim()
        }))
      };
      const result = await App.api('/api/cases/' + encodeURIComponent(caseId), {
        method: 'PUT',
        body: payload
      });

      state.data.name = name;
      state.data.url = url;
      state.data.precondition = result && typeof result.precondition === 'string' ? result.precondition : precondition;
      state.data.steps = payload.steps.map((step) => ({ desc: step.desc, expect: step.expect }));
      if (result && result.set) state.meta.set = result.set;
      if (result && result.last_run) state.meta.last_run = result.last_run;
      if (result) {
        state.meta.dependency = result.dependency || null;
        state.meta.dependencyChain = Array.isArray(result.dependency_chain)
          ? result.dependency_chain
          : [];
      }
      if (result && result.depends_on_case_id !== undefined) {
        const savedId = result.depends_on_case_id === null || result.depends_on_case_id === undefined
          ? null
          : Number(result.depends_on_case_id);
        state.data.dependsOnCaseId = savedId;
      }
      state.meta.dependsOnCaseId = state.data.dependsOnCaseId;
      state.meta.dependencyMissingId = state.meta.dependency && state.meta.dependency.exists === false
        ? state.data.dependsOnCaseId
        : null;
      state.cycleBlocked = false;

      if (result && result.login_state_id !== undefined) {
        const savedLoginId = result.login_state_id === null || result.login_state_id === undefined
          ? null
          : Number(result.login_state_id);
        state.data.loginStateId = savedLoginId;
      }
      if (result) {
        state.meta.loginState = result.login_state || null;
      }

      titleInput.value = name;
      urlInput.value = url;
      preconditionInput.value = state.data.precondition;
      updatePreconditionCount();
      state.snapshot = serialize();

      renderInherit();
      renderDependencySelect();
      renderDependencyState();
      renderLoginStates();
      loadLoginStates();
      document.title = currentName() + ' · 轻测';
      App.toast('已保存 · ' + App.nowTime());
      return true;
    } catch (error) {
      if (error.status === 401) return false;
      const detail = error.detail || error.message;
      App.showError(editorError, detail, /模型|设置/.test(detail)
        ? { linkHref: '/settings', linkLabel: '去配置' }
        : {});
      return false;
    } finally {
      state.saveBusy = false;
      saveButtons.forEach((btn) => App.setBusy(btn, false));
      refreshDirty();
    }
  }

  saveButtons.forEach((btn) => {
    btn.addEventListener('click', () => { saveCase(); });
  });

  document.addEventListener('keydown', (event) => {
    if (!(event.metaKey || event.ctrlKey)) return;
    if (String(event.key).toLowerCase() !== 's') return;
    event.preventDefault();
    if (state.data) saveCase();
  });

  /* ---------------- 运行 ---------------- */

  async function runCase() {
    if (!state.data || state.runBusy || state.saveBusy) return;

    const depId = state.data.dependsOnCaseId;
    if (depId) {
      App.toast('依赖「' + dependencyName(depId) + '」，请到用例集批量执行');
      return;
    }

    const address = resolveAddress();
    if (!address) {
      App.toast('先填被测地址');
      return;
    }
    if (!state.data.steps.length) {
      App.toast('这条用例还没有步骤，先加一步再运行。');
      return;
    }

    App.hideError(editorError);

    if (isDirty()) {
      const saved = await saveCase();
      if (!saved) return;
    }

    state.runBusy = true;
    runButtons.forEach((btn) => App.setBusy(btn, true, '正在启动…'));
    updateRunAvailability();

    try {
      const result = await App.api('/api/cases/' + encodeURIComponent(caseId) + '/runs', { method: 'POST' });
      const runId = result && (result.run_id || result.id);
      if (!runId) throw new Error('没有拿到运行 ID，再试一次。');
      try {
        sessionStorage.setItem('qc.runCase.' + runId, String(caseId));
      } catch (error) {
        /* ignore */
      }
      location.href = '/runs/' + encodeURIComponent(runId);
    } catch (error) {
      if (error.status === 401) return;
      state.runBusy = false;
      runButtons.forEach((btn) => App.setBusy(btn, false));
      const detail = error.detail || error.message || '运行没有启动成功，再试一次。';
      App.showError(editorError, detail, /模型|设置/.test(detail)
        ? { linkHref: '/settings', linkLabel: '去配置' }
        : {});
      App.toast(detail);
      refreshDirty();
    }
  }

  runButtons.forEach((btn) => {
    btn.addEventListener('click', () => { runCase(); });
  });

  /* ---------------- 删除 ---------------- */

  function askDelete() {
    if (!state.data || state.deleting) return;
    const setId = state.meta.set && state.meta.set.id ? state.meta.set.id : '';
    App.confirmDialog({
      title: '删除用例「' + currentName() + '」？',
      text: '删除后不可恢复。',
      okLabel: '删除',
      onOk: async function () {
        state.deleting = true;
        try {
          await App.api('/api/cases/' + encodeURIComponent(caseId), { method: 'DELETE' });
          state.snapshot = serialize();
          App.flash('用例已删除。');
          location.href = setId ? '/sets/' + encodeURIComponent(setId) : '/sets';
        } finally {
          state.deleting = false;
        }
      }
    });
  }

  $('deleteCaseBtn').addEventListener('click', askDelete);

  /* ---------------- 离开拦截 ---------------- */

  App.setLeaveGuard(async function () {
    if (!isDirty() || state.leaving) return true;
    const ok = await App.confirmDialog({
      title: '有改动还没保存',
      text: '现在离开，这次改的内容会丢掉。',
      okLabel: '离开',
      okClass: 'btn-primary',
      cancelLabel: '再想想'
    });
    if (ok) {
      state.leaving = true;
      window.removeEventListener('beforeunload', beforeUnload);
    }
    return ok;
  });

  function beforeUnload(event) {
    if (state.leaving || !isDirty()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  window.addEventListener('beforeunload', beforeUnload);

  /* ---------------- 启动 ---------------- */

  saveButtons.forEach((btn) => { btn.disabled = true; });
  runButtons.forEach((btn) => { btn.disabled = true; });
  $('deleteCaseBtn').disabled = true;

  async function init() {
    const data = await App.initAppPage();
    if (!data) return;
    await load();
  }

  init();
})();
