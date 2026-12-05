/* 轻测 · 用例集列表
 * GET /api/sets 列表；新建 / 重命名（同一个弹窗）/ 删除（确认后普通 Toast，无撤销接口）。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;

  const TINTS = [
    { bg: 'var(--brand-050)', ink: 'var(--brand-600)' },
    { bg: 'var(--coral-050)', ink: 'var(--coral-ink)' },
    { bg: 'var(--sun-050)', ink: 'var(--sun-ink)' },
    { bg: 'var(--mint-050)', ink: 'var(--mint-ink)' }
  ];

  const grid = $('setGrid');
  const empty = $('setEmpty');
  const skeleton = $('setSkeleton');
  const loadError = $('loadError');
  const setForm = $('setForm');
  const submitBtn = $('setNameSubmit');

  let sets = [];
  let modalMode = 'create';
  let editingId = null;
  let submitting = false;

  /* ---------------- 渲染 ---------------- */

  function cardHTML(set, index) {
    const tint = TINTS[index % TINTS.length];
    const initial = (set.name || '?').slice(0, 1);
    const desc = set.description && set.description.trim() ? set.description.trim() : '还没写描述。';
    const host = App.hostOf(set.url) || '未填地址';
    const count = set.case_count === null || set.case_count === undefined ? 0 : set.case_count;
    const lastStatus = set.last_run && set.last_run.status ? set.last_run.status : 'pending';
    const lastRunTitle = set.last_run && set.last_run.finished_at
      ? '最近运行：' + App.formatDateTime(set.last_run.finished_at)
      : '还没有运行过';
    const updated = set.updated_at ? App.formatRelative(set.updated_at) + '更新' : '';

    return '' +
      '<article class="set-card rise" data-set-id="' + esc(set.id) + '" role="button" tabindex="0" ' +
      'style="--delay:' + Math.min(index, 8) * 45 + 'ms" aria-label="打开用例集 ' + esc(set.name) + '">' +
        '<div class="set-top">' +
          '<span class="set-avatar" style="--tint:' + tint.bg + ';--tint-ink:' + tint.ink + '">' + esc(initial) + '</span>' +
          '<div class="set-actions">' +
            '<button class="btn-icon set-run" type="button" data-run-set="' + esc(set.id) + '" aria-label="执行用例集" title="执行用例集">' +
              App.icon('play', 17) +
            '</button>' +
            '<div class="menu-wrap">' +
              '<button class="btn-icon" type="button" data-menu="' + esc(set.id) + '" aria-label="更多操作" aria-haspopup="menu" aria-expanded="false">' +
                App.icon('more', 18) +
              '</button>' +
              '<div class="menu-pop" data-menu-pop="' + esc(set.id) + '" role="menu">' +
                '<button type="button" data-act="rename" data-id="' + esc(set.id) + '" role="menuitem">' +
                  App.icon('edit', 15) + '重命名' +
                '</button>' +
                '<button type="button" class="danger" data-act="delete" data-id="' + esc(set.id) + '" role="menuitem">' +
                  App.icon('trash', 15) + '删除用例集' +
                '</button>' +
              '</div>' +
            '</div>' +
          '</div>' +
        '</div>' +
        '<h3>' + esc(set.name) + '</h3>' +
        '<p class="set-desc' + (desc === '还没写描述。' ? ' is-empty' : '') + '">' + esc(desc) + '</p>' +
        '<div class="set-meta">' +
          '<span class="chip ghost">' + esc(count) + ' 条用例</span>' +
          '<span class="chip ghost">' + esc(host) + '</span>' +
          '<span class="badge ' + App.statusClass(lastStatus) + '" title="' + esc(lastRunTitle) + '">' +
            esc(App.statusLabel(lastStatus)) +
          '</span>' +
          '<span class="time">' + esc(updated) + '</span>' +
        '</div>' +
      '</article>';
  }

  function render() {
    $('setCount').textContent = sets.length + ' 个';
    if (!sets.length) {
      grid.hidden = true;
      grid.innerHTML = '';
      empty.hidden = false;
      return;
    }
    empty.hidden = true;
    grid.hidden = false;
    grid.innerHTML = sets.map(cardHTML).join('');
  }

  function showSkeleton() {
    skeleton.hidden = false;
    grid.hidden = true;
    empty.hidden = true;
  }

  /* ---------------- 加载 ---------------- */

  async function load() {
    showSkeleton();
    App.hideError(loadError);
    try {
      const data = await App.api('/api/sets');
      sets = Array.isArray(data) ? data : [];
      skeleton.hidden = true;
      render();
    } catch (error) {
      skeleton.hidden = true;
      grid.hidden = true;
      empty.hidden = true;
      if (error.status === 401) return;
      App.showError(loadError, error.detail || error.message, {
        actionLabel: '重新加载',
        onAction: load
      });
    }
  }

  /* ---------------- 卡片交互 ---------------- */

  function closeMenus() {
    Array.prototype.forEach.call(document.querySelectorAll('.menu-pop.open'), (pop) => {
      pop.classList.remove('open');
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-menu][aria-expanded="true"]'), (btn) => {
      btn.setAttribute('aria-expanded', 'false');
    });
  }

  function toggleMenu(id) {
    const pop = grid.querySelector('[data-menu-pop="' + id + '"]');
    const btn = grid.querySelector('[data-menu="' + id + '"]');
    if (!pop) return;
    const open = !pop.classList.contains('open');
    closeMenus();
    pop.classList.toggle('open', open);
    if (btn) btn.setAttribute('aria-expanded', String(open));
  }

  function findSet(id) {
    return sets.find((item) => String(item.id) === String(id)) || null;
  }

  grid.addEventListener('click', (event) => {
    const runBtn = event.target.closest('[data-run-set]');
    if (runBtn) {
      event.preventDefault();
      event.stopPropagation();
      closeMenus();
      openRunSet(findSet(runBtn.dataset.runSet));
      return;
    }

    const menuBtn = event.target.closest('[data-menu]');
    if (menuBtn) {
      event.preventDefault();
      event.stopPropagation();
      toggleMenu(menuBtn.dataset.menu);
      return;
    }

    const action = event.target.closest('[data-act]');
    if (action) {
      event.preventDefault();
      event.stopPropagation();
      closeMenus();
      const set = findSet(action.dataset.id);
      if (!set) return;
      if (action.dataset.act === 'rename') openSetModal('rename', set);
      if (action.dataset.act === 'delete') askDelete(set);
      return;
    }

    const card = event.target.closest('[data-set-id]');
    if (!card) return;
    closeMenus();
    location.href = '/sets/' + encodeURIComponent(card.dataset.setId);
  });

  grid.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    if (event.target.closest('[data-menu], [data-act], [data-run-set]')) return;
    const card = event.target.closest('[data-set-id]');
    if (!card) return;
    event.preventDefault();
    location.href = '/sets/' + encodeURIComponent(card.dataset.setId);
  });

  document.addEventListener('click', (event) => {
    if (!event.target.closest('.menu-wrap')) closeMenus();
  });

  /* ---------------- 新建 / 重命名 ---------------- */

  function setFieldError(input, errorEl, message) {
    input.classList.toggle('invalid', Boolean(message));
    errorEl.textContent = message || '';
    errorEl.classList.toggle('show', Boolean(message));
  }

  function openSetModal(mode, set) {
    modalMode = mode;
    editingId = set ? set.id : null;
    $('modalSetTitle').textContent = mode === 'create' ? '新建用例集' : '重命名用例集';
    $('modalSetSub').textContent = mode === 'create'
      ? '一个集对应一个被测系统，集里的用例共用地址。'
      : '改名和改地址都不会影响集里已有的用例。';
    $('setName').value = set ? set.name : '';
    $('setDesc').value = set ? (set.description || '') : '';
    $('setUrl').value = set ? (set.url || '') : '';
    $('setNameErr').classList.remove('show');
    $('setUrlErr').classList.remove('show');
    $('setName').classList.remove('invalid');
    $('setUrl').classList.remove('invalid');
    App.hideError($('setFormError'));
    submitBtn.textContent = mode === 'create' ? '创建' : '保存';
    App.openModal('modalSet');
  }

  function bindNewSetButtons() {
    $('newSetBtn').addEventListener('click', () => openSetModal('create'));
    Array.prototype.forEach.call(document.querySelectorAll('[data-new-set]'), (btn) => {
      btn.addEventListener('click', () => openSetModal('create'));
    });
  }

  setForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (submitting) return;

    const name = $('setName').value.trim();
    const description = $('setDesc').value.trim();
    const url = $('setUrl').value.trim();

    const nameMessage = name ? '' : '给这个集起个名字吧';
    const urlMessage = url && !/^https?:\/\/\S+/i.test(url) ? '地址要以 http:// 或 https:// 开头' : '';
    setFieldError($('setName'), $('setNameErr'), nameMessage);
    setFieldError($('setUrl'), $('setUrlErr'), urlMessage);
    App.hideError($('setFormError'));

    if (nameMessage) { $('setName').focus(); return; }
    if (urlMessage) { $('setUrl').focus(); return; }

    submitting = true;
    App.setBusy(submitBtn, true, modalMode === 'create' ? '正在创建…' : '正在保存…');
    try {
      if (modalMode === 'create') {
        await App.api('/api/sets', { method: 'POST', body: { name: name, description: description, url: url } });
      } else {
        await App.api('/api/sets/' + encodeURIComponent(editingId), {
          method: 'PATCH',
          body: { name: name, description: description, url: url }
        });
      }
      App.closeModal($('modalSet'));
      App.toast(modalMode === 'create' ? '用例集建好了。' : '已保存。');
      await load();
    } catch (error) {
      if (error.status !== 401) {
        App.showError($('setFormError'), error.detail || error.message);
      }
    } finally {
      submitting = false;
      App.setBusy(submitBtn, false);
    }
  });

  /* ---------------- 删除（无撤销接口，普通提示） ---------------- */

  function askDelete(set) {
    const count = set.case_count === null || set.case_count === undefined ? 0 : set.case_count;
    App.confirmDialog({
      title: '删除用例集「' + set.name + '」？',
      text: count > 0
        ? '集下的 ' + count + ' 条用例会一起消失，删除后不可恢复。'
        : '删除后不可恢复。',
      okLabel: '删除',
      onOk: async function () {
        await App.api('/api/sets/' + encodeURIComponent(set.id), { method: 'DELETE' });
        sets = sets.filter((item) => String(item.id) !== String(set.id));
        render();
        App.toast('用例集已删除');
      }
    });
  }

  /* ---------------- 执行用例集 ---------------- */

  const runState = {
    setId: null,
    setName: '',
    setUrl: '',
    cases: [],
    casesById: new Map(),
    selected: new Set(),
    mode: 'parallel',
    forcedSerial: false,
    loading: false,
    submitting: false,
    requestId: 0,
    initialCaseId: null
  };

  function pickerCaseInfo(item) {
    const stepCount = item.step_count === null || item.step_count === undefined ? 0 : Number(item.step_count) || 0;
    const caseUrl = String(item.url || '').trim();
    const setUrl = String(runState.setUrl || '').trim();
    const hasUrl = Boolean(caseUrl || setUrl);
    const reasons = [];
    if (!stepCount) reasons.push('还没有步骤');
    if (!hasUrl) reasons.push('没填被测地址');
    if (item.dependency_missing) reasons.push('原依赖用例已删除，请先修改用例');
    if (item.login_state_id) {
      if (item.login_state_missing) reasons.push('登录态已删除，请先重新选择');
      else if (item.login_state_compatible === false) reasons.push('登录态与用例地址不匹配');
    }
    return {
      stepCount: stepCount,
      runnable: reasons.length === 0,
      reason: reasons.join('，')
    };
  }

  function hasSelectedDependency() {
    return Array.from(runState.selected).some((id) => {
      const item = runState.casesById.get(String(id));
      return Boolean(item && item.depends_on_case_id);
    });
  }

  /* 依赖闭包：返回所有“被选中用例依赖、但没在本次勾选里”的祖先 */
  function computeDependencyMissing() {
    const queue = Array.from(runState.selected);
    const visited = new Set();
    const missing = new Map();

    while (queue.length) {
      const id = String(queue.pop());
      if (visited.has(id)) continue;
      visited.add(id);

      const item = runState.casesById.get(id);
      if (!item || !item.depends_on_case_id) continue;

      const depId = String(item.depends_on_case_id);
      if (!runState.selected.has(depId)) {
        const known = runState.casesById.get(depId);
        missing.set(depId, {
          id: depId,
          known: Boolean(known),
          name: (known && known.name) || item.depends_on_case_name || '前置用例'
        });
      }
      queue.push(depId);
    }

    return Array.from(missing.values());
  }

  function syncPickerChecks() {
    Array.prototype.forEach.call(
      $('execCasePicker').querySelectorAll('[data-pick-case]'),
      (input) => {
        if (input.disabled) return;
        input.checked = runState.selected.has(String(input.value));
      }
    );
  }

  function updateDependencyState() {
    const missing = computeDependencyMissing();
    const hasDependency = hasSelectedDependency();
    runState.forcedSerial = hasDependency;
    if (hasDependency) runState.mode = 'serial';

    Array.prototype.forEach.call(document.querySelectorAll('#modalRunSet [data-mode]'), (btn) => {
      const isParallel = btn.dataset.mode === 'parallel';
      btn.setAttribute('aria-checked', String(btn.dataset.mode === runState.mode));
      btn.disabled = hasDependency && isParallel;
      btn.title = hasDependency && isParallel ? '有前置依赖时只能逐条执行' : '';
    });

    $('execModeHint').hidden = !hasDependency;

    const warning = $('execDepWarning');
    const addButton = $('addMissingDeps');
    if (missing.length) {
      warning.hidden = false;
      $('execDepText').textContent = '缺少前置用例「' + missing.map((item) => item.name).join('、') + '」';
      const addable = missing.some((item) => {
        if (!item.known) return false;
        const known = runState.casesById.get(item.id);
        return Boolean(known) && pickerCaseInfo(known).runnable;
      });
      addButton.hidden = !addable;
      addButton.disabled = !addable;
    } else {
      warning.hidden = true;
      $('execDepText').textContent = '';
      addButton.hidden = false;
      addButton.disabled = true;
    }

    updateRunFooter();
  }

  function addAllDependencies() {
    let guard = 0;
    let added = false;
    while (guard < 30) {
      guard += 1;
      const missing = computeDependencyMissing().filter((item) => {
        if (!item.known) return false;
        const known = runState.casesById.get(item.id);
        return Boolean(known) && pickerCaseInfo(known).runnable;
      });
      if (!missing.length) break;
      missing.forEach((item) => runState.selected.add(item.id));
      added = true;
    }
    if (added) syncPickerChecks();
    updateDependencyState();
  }

  function updateRunFooter() {
    if (runState.submitting) return;
    const count = runState.selected.size;
    const missing = computeDependencyMissing();
    const submit = $('execSubmit');
    const selectAll = $('selectAllCases');
    $('execSelectedCount').textContent = '已选 ' + count + ' 条';
    submit.textContent = '执行 ' + count + ' 条';
    submit.disabled = count === 0 || runState.loading || missing.length > 0;

    const runnable = runState.cases.filter((item) => pickerCaseInfo(item).runnable);
    const allSelected = runnable.length > 0 &&
      runnable.every((item) => runState.selected.has(String(item.id)));
    selectAll.textContent = allSelected ? '取消全选' : '全选可执行';
    selectAll.disabled = runState.loading || runnable.length === 0;
  }

  function setRunMode(mode) {
    if (mode === 'parallel' && runState.forcedSerial) return;
    runState.mode = mode;
    Array.prototype.forEach.call(document.querySelectorAll('#modalRunSet [data-mode]'), (btn) => {
      btn.setAttribute('aria-checked', String(btn.dataset.mode === mode));
    });
  }

  function renderRunCases() {
    const picker = $('execCasePicker');
    const runnable = runState.cases.filter((item) => pickerCaseInfo(item).runnable);

    if (!runState.cases.length) {
      picker.innerHTML = '<div class="empty empty-compact" style="border:none;background:none;padding:28px 16px">' +
        '<p>这个集里还没有用例，先建一条再执行。</p></div>';
      updateDependencyState();
      return;
    }

    picker.innerHTML = runState.cases.map((item) => {
      const info = pickerCaseInfo(item);
      const checked = runState.selected.has(String(item.id));
      const lastStatus = item.last_run && item.last_run.status ? item.last_run.status : 'pending';
      const precondition = String(item.precondition || '').trim();
      const dependencyName = item.depends_on_case_id
        ? (item.depends_on_case_name || '原依赖用例')
        : '';
      const dependencyMissing = Boolean(item.dependency_missing);
      const loginStateName = item.login_state_id
        ? (item.login_state_name || '已删除')
        : '';
      const loginStateIssue = Boolean(item.login_state_id) &&
        (Boolean(item.login_state_missing) || item.login_state_compatible === false);

      const flags = [];
      if (precondition) {
        flags.push(
          '<span class="exec-pick-extra">' +
            '<span class="mini-tag">前置</span>' +
            '<span class="exec-pick-pre" title="' + esc(precondition) + '">' + esc(precondition) + '</span>' +
          '</span>'
        );
      }
      if (dependencyName) {
        flags.push(
          '<span class="exec-pick-dep' + (dependencyMissing ? ' is-warn' : '') + '">依赖：<b>' +
            esc(dependencyName) + '</b>' + (dependencyMissing ? '（已删除）' : '') +
          '</span>'
        );
      }
      if (loginStateName) {
        flags.push(
          '<span class="exec-pick-login' + (loginStateIssue ? ' is-warn' : '') + '">' +
            '<span class="mini-tag is-login">登录态</span>' +
            '<span class="exec-pick-login-name" title="' + esc(item.login_state_reason || '') + '">' +
              esc(loginStateName) +
            '</span>' +
            (loginStateIssue
              ? ' <a class="exec-pick-link" href="/login-state" target="_blank" rel="noopener" data-login-state-link>去处理</a>'
              : '') +
          '</span>'
        );
      }
      if (!info.runnable) {
        flags.push('<span class="exec-pick-reason">' + esc(info.reason) + '</span>');
      }

      return '<label class="exec-pick' + (info.runnable ? '' : ' is-disabled') + '">' +
        '<input type="checkbox" data-pick-case value="' + esc(item.id) + '"' +
          (checked ? ' checked' : '') + (info.runnable ? '' : ' disabled') + '>' +
        '<span class="exec-pick-main">' +
          '<span class="exec-pick-name">' + esc(item.name) + '</span>' +
          '<span class="exec-pick-sub">' + info.stepCount + ' 步</span>' +
          flags.join('') +
        '</span>' +
        App.statusBadge(lastStatus) +
      '</label>';
    }).join('');

    const allBtn = $('selectAllCases');
    allBtn.disabled = runState.loading || runnable.length === 0;
    updateDependencyState();
  }

  async function loadRunCases() {
    const requestId = ++runState.requestId;
    const setId = runState.setId;
    const picker = $('execCasePicker');
    picker.innerHTML = '<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>';
    runState.loading = true;
    $('selectAllCases').disabled = true;
    $('execSubmit').disabled = true;
    App.hideError($('execFormError'));

    try {
      const data = await App.api('/api/sets/' + encodeURIComponent(setId) + '/cases');
      if (requestId !== runState.requestId) return;

      const set = data && data.set ? data.set : {};
      runState.setName = set.name || runState.setName;
      runState.setUrl = set.url || runState.setUrl;
      runState.cases = data && Array.isArray(data.cases) ? data.cases : [];
      runState.casesById = new Map(runState.cases.map((item) => [String(item.id), item]));
      runState.loading = false;

      $('modalRunSetSub').textContent = runState.cases.length
        ? '共 ' + runState.cases.length + ' 条用例；不可执行的会标出来。'
        : '这个集里还没有用例。';

      // 默认全选可执行
      runState.selected = new Set(
        runState.cases
          .filter((item) => pickerCaseInfo(item).runnable)
          .map((item) => String(item.id))
      );

      // 从编辑器“去批量执行”过来时，只保留目标用例，缺依赖会立刻提示
      if (runState.initialCaseId) {
        const targetId = String(runState.initialCaseId);
        const target = runState.casesById.get(targetId);
        if (target && pickerCaseInfo(target).runnable) {
          runState.selected = new Set([targetId]);
        }
        runState.initialCaseId = null;
      }

      renderRunCases();
    } catch (error) {
      if (requestId !== runState.requestId) return;
      runState.loading = false;
      if (error.status === 401) return;
      picker.innerHTML = '';
      $('modalRunSetSub').textContent = '用例没读出来，再试一次。';
      App.showError($('execFormError'), error.detail || error.message, {
        actionLabel: '重新加载',
        onAction: loadRunCases
      });
      updateRunFooter();
    }
  }

  function openRunSet(set) {
    if (!set) return;
    runState.setId = set.id;
    runState.setName = set.name || '用例集';
    runState.setUrl = set.url || '';
    runState.cases = [];
    runState.casesById = new Map();
    runState.selected = new Set();
    runState.mode = 'parallel';
    runState.forcedSerial = false;
    runState.loading = true;
    runState.submitting = false;
    runState.requestId += 1;

    $('modalRunSetTitle').textContent = '执行「' + runState.setName + '」';
    $('modalRunSetSub').textContent = '正在读取用例…';
    $('execSelectedCount').textContent = '已选 0 条';
    $('execDepWarning').hidden = true;
    $('execDepText').textContent = '';
    $('execModeHint').hidden = true;
    $('addMissingDeps').hidden = false;
    $('addMissingDeps').disabled = true;
    Array.prototype.forEach.call(document.querySelectorAll('#modalRunSet [data-mode]'), (btn) => {
      btn.disabled = false;
      btn.title = '';
    });
    const submit = $('execSubmit');
    submit.textContent = '执行 0 条';
    submit.disabled = true;
    setRunMode('parallel');
    App.hideError($('execFormError'));
    $('execCasePicker').innerHTML = '';
    App.openModal('modalRunSet');
    loadRunCases();
  }

  $('execCasePicker').addEventListener('change', (event) => {
    const input = event.target.closest('[data-pick-case]');
    if (!input) return;
    const id = String(input.value);
    if (input.checked) runState.selected.add(id);
    else runState.selected.delete(id);
    updateDependencyState();
  });

  $('execCasePicker').addEventListener('click', (event) => {
    const link = event.target.closest('[data-login-state-link]');
    if (!link) return;
    event.preventDefault();
    event.stopPropagation();
    window.open(link.getAttribute('href'), '_blank', 'noopener');
  });

  $('selectAllCases').addEventListener('click', () => {
    if (runState.loading) return;
    const runnable = runState.cases.filter((item) => pickerCaseInfo(item).runnable);
    if (!runnable.length) return;
    const allSelected = runnable.every((item) => runState.selected.has(String(item.id)));
    if (allSelected) {
      runState.selected.clear();
    } else {
      runnable.forEach((item) => runState.selected.add(String(item.id)));
    }
    Array.prototype.forEach.call(
      $('execCasePicker').querySelectorAll('[data-pick-case]'),
      (input) => {
        if (input.disabled) return;
        input.checked = runState.selected.has(String(input.value));
      }
    );
    updateDependencyState();
  });

  $('addMissingDeps').addEventListener('click', addAllDependencies);

  Array.prototype.forEach.call(document.querySelectorAll('#modalRunSet [data-mode]'), (btn) => {
    btn.addEventListener('click', () => setRunMode(btn.dataset.mode));
  });

  $('execSubmit').addEventListener('click', async () => {
    if (runState.submitting || runState.loading) return;
    const ids = Array.from(runState.selected).map((value) => Number(value)).filter((value) => !isNaN(value));
    if (!ids.length) return;

    App.hideError($('execFormError'));
    if (ids.length > 20) {
      App.showError($('execFormError'), '一次最多执行 20 条用例，先少选几条。');
      return;
    }

    const missing = computeDependencyMissing();
    if (missing.length) {
      App.showError($('execFormError'), '缺少前置用例「' +
        missing.map((item) => item.name).join('、') + '」，请一起勾选。');
      return;
    }

    const mode = (runState.forcedSerial || hasSelectedDependency()) ? 'serial' : runState.mode;

    runState.submitting = true;
    const submit = $('execSubmit');
    App.setBusy(submit, true, '正在启动…');

    try {
      const result = await App.api('/api/sets/' + encodeURIComponent(runState.setId) + '/runs', {
        method: 'POST',
        body: { case_ids: ids, mode: mode }
      });
      const batchId = result && (result.batch_id || result.id);
      if (!batchId) throw new Error('没有拿到批次 ID，再试一次。');
      location.href = '/batches/' + encodeURIComponent(batchId);
    } catch (error) {
      if (error.status !== 401) {
        const detail = error.detail || error.message;
        App.showError($('execFormError'), detail);
        App.toast(detail);
      }
      runState.submitting = false;
      App.setBusy(submit, false);
      updateRunFooter();
    }
  });

  /* ---------------- 启动 ---------------- */

  async function init() {
    bindNewSetButtons();
    const data = await App.initAppPage();
    if (!data) return;
    await load();

    const params = new URLSearchParams(location.search);
    const runCase = params.get('runCase');
    const setId = params.get('setId');
    if (!runCase || !setId) return;
    const target = sets.find((item) => String(item.id) === String(setId));
    if (!target) return;
    runState.initialCaseId = runCase;
    openRunSet(target);
  }

  init();
})();
