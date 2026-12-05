/* 轻测 · 某用例集下的用例列表
 * 路由 /sets/<id>；GET /api/sets/{id}/cases；新建用例后直接进编辑页。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const esc = App.escapeHtml;

  const parts = location.pathname.split('/').filter(Boolean);
  const setId = parts[0] === 'sets' ? parts[1] : '';
  if (!setId) {
    location.href = '/sets';
    return;
  }

  const list = $('caseList');
  const empty = $('caseEmpty');
  const skeleton = $('caseSkeleton');
  const loadError = $('loadError');
  const caseForm = $('caseForm');
  const submitBtn = $('caseNameSubmit');

  let setInfo = null;
  let cases = [];
  let submitting = false;

  /* ---------------- 渲染 ---------------- */

  function renderSetInfo(set) {
    const count = set.case_count === null || set.case_count === undefined ? cases.length : set.case_count;
    $('crumbSet').textContent = set.name || '用例集';
    $('setTitle').textContent = set.name || '用例集';
    $('setDesc').textContent = set.description && set.description.trim() ? set.description.trim() : '还没写描述。';
    $('setUrl').textContent = App.hostOf(set.url) || '未填地址';
    $('setCaseCount').textContent = count + ' 条用例';
    document.title = (set.name || '用例') + ' · 轻测';
  }

  function rowHTML(item, index) {
    const stepCount = item.step_count === null || item.step_count === undefined
      ? (Array.isArray(item.steps) ? item.steps.length : 0)
      : item.step_count;
    const lastStatus = item.last_run && item.last_run.status ? item.last_run.status : 'pending';
    const lastTitle = item.last_run && item.last_run.finished_at
      ? '最近运行：' + App.formatDateTime(item.last_run.finished_at)
      : '还没有运行过';
    const updated = item.updated_at ? '更新于 ' + App.formatRelative(item.updated_at) : '还没保存';

    return '' +
      '<button class="case-row rise" type="button" data-case-id="' + esc(item.id) + '" ' +
      'style="--delay:' + Math.min(index, 10) * 45 + 'ms" aria-label="编辑用例 ' + esc(item.name) + '">' +
        '<span class="case-index">' + String(index + 1).padStart(2, '0') + '</span>' +
        '<span class="case-main">' +
          '<span class="case-name">' + esc(item.name) + '</span>' +
          '<span class="case-sub">' + esc(stepCount) + ' 个步骤 · ' + esc(updated) + '</span>' +
        '</span>' +
        '<span class="badge ' + App.statusClass(lastStatus) + '" title="' + esc(lastTitle) + '">' +
          esc(App.statusLabel(lastStatus)) +
        '</span>' +
        App.icon('chev', 18, 'chev') +
      '</button>';
  }

  function render() {
    $('setCaseCount').textContent = cases.length + ' 条用例';
    if (!cases.length) {
      list.hidden = true;
      list.innerHTML = '';
      empty.hidden = false;
      return;
    }
    empty.hidden = true;
    list.hidden = false;
    list.innerHTML = cases.map(rowHTML).join('');
  }

  function showSkeleton() {
    skeleton.hidden = false;
    list.hidden = true;
    empty.hidden = true;
  }

  /* ---------------- 加载 ---------------- */

  async function load() {
    showSkeleton();
    App.hideError(loadError);
    try {
      const data = await App.api('/api/sets/' + encodeURIComponent(setId) + '/cases');
      setInfo = data && data.set ? data.set : null;
      cases = data && Array.isArray(data.cases) ? data.cases : [];
      if (!setInfo) throw new Error('没有拿到用例集信息，刷新试试。');
      skeleton.hidden = true;
      renderSetInfo(setInfo);
      render();
    } catch (error) {
      skeleton.hidden = true;
      list.hidden = true;
      empty.hidden = true;
      if (error.status === 401) return;

      if (error.status === 404) {
        $('setTitle').textContent = '找不到这个用例集';
        $('setDesc').textContent = '它可能已经被删了，或者链接不对。';
        $('newCaseBtn').hidden = true;
        App.showError(loadError, '没有找到这个用例集，它可能已经被删了。', {
          linkHref: '/sets',
          linkLabel: '回用例集列表'
        });
        return;
      }

      App.showError(loadError, error.detail || error.message, {
        actionLabel: '重新加载',
        onAction: load
      });
    }
  }

  /* ---------------- 交互 ---------------- */

  list.addEventListener('click', (event) => {
    const row = event.target.closest('[data-case-id]');
    if (!row) return;
    location.href = '/editor/' + encodeURIComponent(row.dataset.caseId);
  });

  function openCaseModal() {
    $('caseName').value = '';
    $('caseNameErr').classList.remove('show');
    $('caseName').classList.remove('invalid');
    App.openModal('modalCase');
  }

  $('newCaseBtn').addEventListener('click', openCaseModal);
  Array.prototype.forEach.call(document.querySelectorAll('[data-new-case]'), (btn) => {
    btn.addEventListener('click', openCaseModal);
  });

  caseForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (submitting) return;

    const name = $('caseName').value.trim();
    const bad = !name;
    $('caseNameErr').classList.toggle('show', bad);
    $('caseName').classList.toggle('invalid', bad);
    if (bad) {
      $('caseName').focus();
      return;
    }

    submitting = true;
    App.setBusy(submitBtn, true, '正在创建…');
    try {
      const created = await App.api('/api/sets/' + encodeURIComponent(setId) + '/cases', {
        method: 'POST',
        body: { name: name }
      });
      const newId = created && (created.id || created.case_id);
      if (!newId) {
        App.closeModal($('modalCase'));
        App.toast('用例建好了。');
        await load();
        return;
      }
      App.closeModal($('modalCase'));
      App.flash('用例建好了，写下第一步吧。');
      location.href = '/editor/' + encodeURIComponent(newId);
    } catch (error) {
      if (error.status !== 401) App.toast(error.detail || error.message);
    } finally {
      submitting = false;
      App.setBusy(submitBtn, false);
    }
  });

  async function init() {
    const data = await App.initAppPage();
    if (!data) return;
    await load();
  }

  init();
})();
