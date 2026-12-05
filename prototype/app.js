/* 轻测 · 原型交互
 * 全部为前端模拟数据，不调用后端。用于确认信息层级、视觉和交互节奏。
 */

(function () {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ============================ 模拟数据 ============================ */

  const user = { username: 'zhangsan', name: '张同学' };

  const state = {
    sets: [
      {
        id: 1,
        name: '登录与账号',
        desc: '登录、注册、退出三条主流程，正常和异常都覆盖。',
        url: 'https://demo.example.com',
        updated: '2 小时前',
        cases: [
          {
            id: 101,
            name: '登录成功',
            url: '',
            updated: '2 小时前',
            steps: [
              { desc: '打开登录页，输入正确的用户名和密码', expect: '页面提示登录成功，并跳转到首页' },
              { desc: '查看首页右上角', expect: '显示当前登录用户的昵称' },
            ],
          },
          {
            id: 102,
            name: '密码错误提示',
            url: '',
            updated: '昨天',
            steps: [
              { desc: '输入正确用户名和一个错误密码', expect: '提示用户名或密码不正确' },
              { desc: '观察密码输入框', expect: '密码清空，焦点回到密码框' },
            ],
          },
          {
            id: 103,
            name: '注册新账号',
            url: 'https://demo.example.com/register',
            updated: '3 天前',
            steps: [
              { desc: '打开注册页，填写用户名、密码和确认密码', expect: '表单可以正常填写' },
              { desc: '点击注册', expect: '提示注册成功并自动登录' },
              { desc: '刷新页面', expect: '仍然是登录状态' },
            ],
          },
        ],
      },
      {
        id: 2,
        name: '订单结算',
        desc: '购物车、优惠券、支付回调，重点覆盖金额计算。',
        url: 'https://shop.example.com',
        updated: '昨天',
        cases: [
          {
            id: 201,
            name: '优惠券抵扣后金额正确',
            url: '',
            updated: '昨天',
            steps: [
              { desc: '加入一件 199 元的商品，使用满 100 减 20 的券', expect: '应付金额显示 179 元' },
              { desc: '提交订单', expect: '订单详情里的实付金额也是 179 元' },
            ],
          },
          {
            id: 202,
            name: '库存不足时无法下单',
            url: '',
            updated: '2 天前',
            steps: [
              { desc: '选择一件库存为 0 的商品', expect: '加购按钮置灰并提示已售罄' },
            ],
          },
        ],
      },
      {
        id: 3,
        name: '商品管理',
        desc: '后台的上下架、库存和批量改价，还没开始写。',
        url: '',
        updated: '3 天前',
        cases: [],
      },
    ],
    currentSetId: null,
    editor: null,
    snapshot: null,
    confirmAction: null,
  };

  /* ============================ 通用小工具 ============================ */

  function esc(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function hostOf(url) {
    try {
      return new URL(url).host;
    } catch (error) {
      return url.replace(/^https?:\/\//, '').split('/')[0];
    }
  }

  function findSet(id) {
    return state.sets.find((item) => item.id === id);
  }

  function findCase(set, id) {
    return set ? set.cases.find((item) => item.id === id) : null;
  }

  function nowTime() {
    const date = new Date();
    return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`;
  }

  /* ============================ Toast ============================ */

  const toastEl = $('#toast');
  const toastText = $('#toastText');
  const toastAction = $('#toastAction');
  let toastTimer = null;

  function toast(message, options = {}) {
    clearTimeout(toastTimer);
    toastText.textContent = message;

    if (options.actionLabel && typeof options.onAction === 'function') {
      toastAction.textContent = options.actionLabel;
      toastAction.style.display = '';
      toastAction.onclick = () => {
        hideToast();
        options.onAction();
      };
    } else {
      toastAction.style.display = 'none';
      toastAction.onclick = null;
    }

    toastEl.classList.add('show');
    toastTimer = setTimeout(hideToast, options.duration || 3200);
  }

  function hideToast() {
    toastEl.classList.remove('show');
    clearTimeout(toastTimer);
  }

  /* ============================ 弹窗 ============================ */

  function openModal(id) {
    const modal = document.getElementById(id);
    if (!modal) return;
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
    setTimeout(() => {
      const focusable = modal.querySelector('input, textarea, button');
      if (focusable) focusable.focus();
    }, 60);
  }

  function closeModal(modal) {
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    if (!$$('.modal.open').length) document.body.style.overflow = '';
  }

  function closeAllModals() {
    $$('.modal.open').forEach(closeModal);
  }

  function confirmDialog({ title, text, okLabel = '删除', onOk }) {
    $('#confirmTitle').textContent = title;
    $('#confirmText').textContent = text;
    const ok = $('#confirmOk');
    ok.textContent = okLabel;
    state.confirmAction = onOk || null;
    openModal('modalConfirm');
    setTimeout(() => ok.focus(), 60);
  }

  document.addEventListener('click', (event) => {
    const closer = event.target.closest('[data-close]');
    if (closer) {
      closeModal(closer.closest('.modal'));
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      if ($$('.modal.open').length) closeAllModals();
      else closeUserMenu();
    }
  });

  $('#confirmOk').addEventListener('click', () => {
    const action = state.confirmAction;
    state.confirmAction = null;
    closeModal($('#modalConfirm'));
    if (action) action();
  });

  /* ============================ 登录 / 注册 ============================ */

  const loginScreen = $('#screen-login');
  const app = $('#app');
  const authForm = $('#authForm');
  const authPanel = $('.auth-form');
  const authTabs = $('.auth-tabs');
  const authTitle = $('#authTitle');
  const authSub = $('#authSub');
  const authError = $('#authError');
  const authSubmit = $('#authSubmit');
  const authSubmitText = $('#authSubmitText');
  const authSubmitHover = $('#authSubmitHover');
  const usernameInput = $('#loginUser');
  const passwordInput = $('#loginPass');
  const confirmInput = $('#regConfirm');
  const nicknameInput = $('#regName');

  const authCopy = {
    login: {
      title: '欢迎回来',
      sub: '继续把该测的测完。',
      submit: '登录',
      switch: '还没有账号？<button type="button" id="authSwitch">注册一个</button>',
      loading: '正在登录…',
    },
    register: {
      title: '建个账号',
      sub: '30 秒，开始你的第一条用例。',
      submit: '创建账号',
      switch: '已经有账号？<button type="button" id="authSwitch">去登录</button>',
      loading: '正在创建…',
    },
  };

  let authMode = 'login';

  function setAuthMode(mode) {
    authMode = mode;
    authPanel.dataset.mode = mode;
    authTabs.dataset.active = mode;
    $('#tabLogin').setAttribute('aria-selected', String(mode === 'login'));
    $('#tabRegister').setAttribute('aria-selected', String(mode === 'register'));

    const copy = authCopy[mode];
    authTitle.textContent = copy.title;
    authSub.textContent = copy.sub;
    authSubmitText.textContent = copy.submit;
    authSubmitHover.textContent = copy.submit;
    passwordInput.setAttribute('autocomplete', mode === 'login' ? 'current-password' : 'new-password');
    $('#authSwitchWrap').innerHTML = copy.switch;
    $('#authSwitch').addEventListener('click', () => {
      setAuthMode(authMode === 'login' ? 'register' : 'login');
      setTimeout(() => usernameInput.focus(), 50);
    });

    clearAuthErrors();
    if (window.LiteChar) window.LiteChar.reset();
  }

  function clearAuthErrors() {
    authError.classList.remove('show');
    authError.textContent = '';
    ['loginUser', 'loginPass', 'regConfirm', 'regName'].forEach((id) => {
      const input = document.getElementById(id);
      if (input) input.classList.remove('invalid');
    });
    ['errUser', 'errPass', 'errConfirm'].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.classList.remove('show');
    });
    authSubmit.disabled = false;
    authSubmitText.textContent = authCopy[authMode].submit;
    authSubmitHover.textContent = authCopy[authMode].submit;
  }

  function fieldError(inputId, errorId, show) {
    const input = document.getElementById(inputId);
    const error = document.getElementById(errorId);
    if (input) input.classList.toggle('invalid', show);
    if (error) error.classList.toggle('show', show);
  }

  $('#tabLogin').addEventListener('click', () => setAuthMode('login'));
  $('#tabRegister').addEventListener('click', () => setAuthMode('register'));

  function validateAuth() {
    let firstInvalid = null;
    const nameOk = usernameInput.value.trim().length >= 3;
    const passOk = passwordInput.value.length >= 6;

    fieldError('loginUser', 'errUser', !nameOk);
    fieldError('loginPass', 'errPass', !passOk);
    if (!nameOk) firstInvalid = firstInvalid || usernameInput;
    if (!passOk) firstInvalid = firstInvalid || passwordInput;

    let confirmOk = true;
    if (authMode === 'register') {
      confirmOk = confirmInput.value === passwordInput.value && confirmInput.value.length > 0;
      fieldError('regConfirm', 'errConfirm', !confirmOk);
      if (!confirmOk) firstInvalid = firstInvalid || confirmInput;
    }

    if (firstInvalid) firstInvalid.focus();
    return nameOk && passOk && confirmOk;
  }

  authForm.addEventListener('submit', (event) => {
    event.preventDefault();
    clearAuthErrors();
    if (!validateAuth()) return;

    const submitting = authMode === 'login' ? authCopy.login.loading : authCopy.register.loading;
    authSubmit.disabled = true;
    authSubmitText.textContent = submitting;

    setTimeout(() => {
      const password = passwordInput.value;
      const wrong = password.toLowerCase().startsWith('wrong') || usernameInput.value.trim() === 'error';

      if (wrong) {
        authSubmit.disabled = false;
        authSubmitText.textContent = authCopy[authMode].submit;
        authError.textContent = '用户名或密码不对，再试一次。';
        authError.classList.add('show');
        passwordInput.classList.add('invalid');
        if (window.LiteChar) window.LiteChar.triggerError();
        passwordInput.select();
        return;
      }

      if (window.LiteChar) window.LiteChar.celebrate();
      user.name = (nicknameInput.value.trim() || usernameInput.value.trim());
      user.username = usernameInput.value.trim();
      updateUserUI();

      setTimeout(() => {
        enterApp();
        toast(authMode === 'login' ? '登录成功，欢迎回来。' : '账号建好了，开始吧。');
      }, 700);
    }, 850);
  });

  function enterApp() {
    loginScreen.classList.remove('active');
    app.style.display = 'block';
    document.body.style.overflow = '';
    renderGreeting();
    renderSets();
    showScreen('home');
  }

  function updateUserUI() {
    $('#userName').textContent = user.name;
    $('#userAvatar').textContent = user.name.slice(0, 1).toUpperCase();
  }

  usernameInput.addEventListener('input', () => {
    fieldError('loginUser', 'errUser', false);
    authError.classList.remove('show');
  });

  passwordInput.addEventListener('input', () => {
    fieldError('loginPass', 'errPass', false);
    authError.classList.remove('show');
  });

  confirmInput.addEventListener('input', () => fieldError('regConfirm', 'errConfirm', false));

  setAuthMode('login');

  /* ============================ 屏幕切换 ============================ */

  function showScreen(name) {
    $$('.screen').forEach((screen) => screen.classList.remove('active'));
    const target = document.getElementById('screen-' + name);
    if (target) target.classList.add('active');
    window.scrollTo(0, 0);
  }

  function currentScreen() {
    const active = $('.screen.active');
    return active ? active.id.replace('screen-', '') : '';
  }

  function isEditorDirty() {
    return Boolean(state.editor) && JSON.stringify(state.editor) !== state.snapshot;
  }

  function attemptLeave(action) {
    if (currentScreen() !== 'editor' || !isEditorDirty()) {
      action();
      return;
    }
    confirmDialog({
      title: '有改动还没保存',
      text: '现在离开，这次改的内容会丢掉。',
      okLabel: '离开',
      onOk: action,
    });
  }

  document.addEventListener('click', (event) => {
    const nav = event.target.closest('[data-nav]');
    if (!nav) return;
    event.preventDefault();
    const target = nav.dataset.nav;
    attemptLeave(() => {
      if (target === 'home') renderGreeting();
      if (target === 'sets') renderSets();
      showScreen(target);
    });
  });

  /* ============================ 首页问候 ============================ */

  function greetingFor(hour, minute) {
    const minutes = hour * 60 + minute;
    if (minutes >= 300 && minutes < 540) {
      return { text: '早上好，', sub: '今天的第一条用例，先挑最有把握的那条。' };
    }
    if (minutes >= 540 && minutes < 690) {
      return { text: '上午好，', sub: '状态最好的一段时间，适合啃最难的用例。' };
    }
    if (minutes >= 690 && minutes < 810) {
      return { text: '中午好，', sub: '跑用例的间隙，也记得给自己充会儿电。' };
    }
    if (minutes >= 810 && minutes < 1080) {
      return { text: '下午好，', sub: '稳稳地把今天的回归跑完。' };
    }
    return { text: '晚上好，', sub: '收个尾，没跑完的留给明天。' };
  }

  function renderGreeting() {
    const date = new Date();
    const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][date.getDay()];
    $('#greetDate').textContent = `${date.getMonth() + 1} 月 ${date.getDate()} 日 · ${week}`;
    const copy = greetingFor(date.getHours(), date.getMinutes());
    $('#greetText').textContent = copy.text;
    $('#greetName').textContent = user.name;
    $('#greetSub').textContent = copy.sub;
  }

  $('#quickCard').addEventListener('click', (event) => {
    event.preventDefault();
    toast('这里会跳转到现有的 /quick 页面（原型里没搬过来）。');
  });

  /* ============================ 用户菜单 ============================ */

  const userTrigger = $('#userTrigger');
  const userMenu = $('#userMenu');

  function closeUserMenu() {
    userMenu.classList.remove('open');
    userTrigger.setAttribute('aria-expanded', 'false');
  }

  userTrigger.addEventListener('click', (event) => {
    event.stopPropagation();
    const open = userMenu.classList.toggle('open');
    userTrigger.setAttribute('aria-expanded', String(open));
  });

  document.addEventListener('click', (event) => {
    if (!event.target.closest('.user')) closeUserMenu();
  });

  $('#menuLogout').addEventListener('click', () => {
    closeUserMenu();
    attemptLeave(() => {
      state.editor = null;
      state.snapshot = null;
      app.style.display = 'none';
      loginScreen.classList.add('active');
      setAuthMode('login');
      passwordInput.value = '';
      if (window.LiteChar) window.LiteChar.reset();
      toast('已退出登录。');
    });
  });

  /* ============================ 用例集 ============================ */

  const setGrid = $('#setGrid');
  const tintList = [
    { bg: 'var(--brand-050)', ink: 'var(--brand-600)' },
    { bg: 'var(--coral-050)', ink: 'var(--coral-ink)' },
    { bg: 'var(--sun-050)', ink: 'var(--sun-ink)' },
    { bg: 'var(--mint-050)', ink: 'var(--mint-ink)' },
  ];

  function renderSets() {
    $('#setCount').textContent = `${state.sets.length} 个`;
    $('#setEmpty').style.display = state.sets.length ? 'none' : 'flex';
    setGrid.style.display = state.sets.length ? 'grid' : 'none';

    setGrid.innerHTML = state.sets.map((set, index) => {
      const tint = tintList[index % tintList.length];
      const urlText = set.url ? hostOf(set.url) : '未填地址';
      return `
        <article class="set-card rise" data-set-id="${set.id}" tabindex="0" role="button" aria-label="打开用例集 ${esc(set.name)}">
          <div class="set-top">
            <span class="set-avatar" style="--tint:${tint.bg};--tint-ink:${tint.ink}">${esc(set.name.slice(0, 1))}</span>
            <div class="menu-wrap">
              <button class="btn-icon" data-menu="${set.id}" aria-label="更多操作" aria-haspopup="menu">
                <svg width="18" height="18" fill="currentColor"><use href="#i-more"/></svg>
              </button>
              <div class="menu-pop" data-menu-pop="${set.id}" role="menu">
                <button type="button" data-act="rename" data-id="${set.id}">重命名</button>
                <button type="button" class="danger" data-act="delete" data-id="${set.id}">删除用例集</button>
              </div>
            </div>
          </div>
          <h3>${esc(set.name)}</h3>
          <p class="set-desc">${esc(set.desc || '还没写描述。')}</p>
          <div class="set-meta">
            <span class="chip ghost">${set.cases.length} 条用例</span>
            <span class="chip ghost">${esc(urlText)}</span>
            <span class="time">${esc(set.updated)}</span>
          </div>
        </article>`;
    }).join('');
  }

  setGrid.addEventListener('click', (event) => {
    const menuBtn = event.target.closest('[data-menu]');
    if (menuBtn) {
      event.stopPropagation();
      const pop = setGrid.querySelector(`[data-menu-pop="${menuBtn.dataset.menu}"]`);
      $$('.menu-pop.open').forEach((item) => {
        if (item !== pop) item.classList.remove('open');
      });
      pop.classList.toggle('open');
      return;
    }

    const action = event.target.closest('[data-act]');
    if (action) {
      event.stopPropagation();
      const id = Number(action.dataset.id);
      $$('.menu-pop.open').forEach((item) => item.classList.remove('open'));
      if (action.dataset.act === 'delete') deleteSet(id);
      if (action.dataset.act === 'rename') openSetModal('rename', findSet(id));
      return;
    }

    const card = event.target.closest('[data-set-id]');
    if (card) openSet(Number(card.dataset.setId));
  });

  setGrid.addEventListener('keydown', (event) => {
    const card = event.target.closest('[data-set-id]');
    if (card && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      openSet(Number(card.dataset.setId));
    }
  });

  document.addEventListener('click', (event) => {
    if (!event.target.closest('.menu-wrap')) {
      $$('.menu-pop.open').forEach((item) => item.classList.remove('open'));
    }
  });

  function openSet(id) {
    const set = findSet(id);
    if (!set) return;
    state.currentSetId = id;
    attemptLeave(() => {
      renderCases();
      showScreen('cases');
    });
  }

  /* ---------- 新建 / 重命名用例集 ---------- */

  let setModalMode = 'create';
  let editingSetId = null;

  function openSetModal(mode, set) {
    setModalMode = mode;
    editingSetId = set ? set.id : null;
    $('#modalSetTitle').textContent = mode === 'create' ? '新建用例集' : '重命名用例集';
    $('#setName').value = set ? set.name : '';
    $('#setDesc').value = set ? set.desc : '';
    $('#setUrl').value = set ? set.url : '';
    $('#setNameErr').classList.remove('show');
    $('#setUrlErr').classList.remove('show');
    $('#setName').classList.remove('invalid');
    $('#setUrl').classList.remove('invalid');
    openModal('modalSet');
  }

  $('#newSetBtn').addEventListener('click', () => openSetModal('create'));
  $$('[data-new-set]').forEach((btn) => btn.addEventListener('click', () => openSetModal('create')));

  $('#setForm').addEventListener('submit', (event) => {
    event.preventDefault();
    const name = $('#setName').value.trim();
    const desc = $('#setDesc').value.trim();
    const url = $('#setUrl').value.trim();

    $('#setNameErr').classList.toggle('show', !name);
    $('#setName').classList.toggle('invalid', !name);

    const urlBad = Boolean(url) && !/^https?:\/\/.+/i.test(url);
    $('#setUrlErr').classList.toggle('show', urlBad);
    $('#setUrl').classList.toggle('invalid', urlBad);

    if (!name || urlBad) {
      if (!name) $('#setName').focus();
      else $('#setUrl').focus();
      return;
    }

    if (setModalMode === 'create') {
      state.sets.unshift({
        id: Date.now(),
        name,
        desc,
        url,
        updated: '刚刚',
        cases: [],
      });
      toast('用例集建好了。');
    } else {
      const set = findSet(editingSetId);
      if (set) {
        set.name = name;
        set.desc = desc;
        set.url = url;
        set.updated = '刚刚';
        toast('已保存。');
      }
    }

    closeModal($('#modalSet'));
    renderSets();
  });

  function deleteSet(id) {
    const index = state.sets.findIndex((item) => item.id === id);
    if (index < 0) return;
    const set = state.sets[index];
    confirmDialog({
      title: `删除用例集「${set.name}」？`,
      text: set.cases.length
        ? `集下的 ${set.cases.length} 条用例会一起消失，删除后不可恢复。`
        : '删除后不可恢复。',
      onOk: () => {
        state.sets.splice(index, 1);
        renderSets();
        toast('用例集已删除。', {
          actionLabel: '撤销',
          duration: 5000,
          onAction: () => {
            state.sets.splice(index, 0, set);
            renderSets();
            toast('已恢复。');
          },
        });
      },
    });
  }

  /* ============================ 用例列表 ============================ */

  function renderCases() {
    const set = findSet(state.currentSetId);
    if (!set) return;

    $('#caseSetCrumb').textContent = set.name;
    $('#caseSetTitle').textContent = set.name;
    $('#caseSetDesc').textContent = set.desc || '还没写描述。';
    $('#caseSetUrl').textContent = set.url ? hostOf(set.url) : '未填地址';
    $('#caseSetCount').textContent = `${set.cases.length} 条用例`;
    $('#caseSetCount').className = 'chip ghost';

    const list = $('#caseList');
    list.style.display = set.cases.length ? 'flex' : 'none';
    $('#caseEmpty').style.display = set.cases.length ? 'none' : 'flex';

    list.innerHTML = set.cases.map((item, index) => `
      <button class="case-row rise" data-case-id="${item.id}">
        <span class="case-index">${String(index + 1).padStart(2, '0')}</span>
        <span class="case-main">
          <span class="case-name">${esc(item.name)}</span>
          <span class="case-sub">${item.steps.length} 个步骤 · ${esc(item.updated)}更新</span>
        </span>
        <svg class="chev" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><use href="#i-chev"/></svg>
      </button>`).join('');
  }

  $('#caseList').addEventListener('click', (event) => {
    const row = event.target.closest('[data-case-id]');
    if (row) {
      const set = findSet(state.currentSetId);
      const item = findCase(set, Number(row.dataset.caseId));
      if (item) openEditor(set, item);
    }
  });

  $('#newCaseBtn').addEventListener('click', () => openCaseModal());
  $$('[data-new-case]').forEach((btn) => btn.addEventListener('click', () => openCaseModal()));

  function openCaseModal() {
    $('#caseName').value = '';
    $('#caseNameErr').classList.remove('show');
    $('#caseName').classList.remove('invalid');
    openModal('modalCase');
  }

  $('#caseForm').addEventListener('submit', (event) => {
    event.preventDefault();
    const name = $('#caseName').value.trim();
    const bad = !name;
    $('#caseNameErr').classList.toggle('show', bad);
    $('#caseName').classList.toggle('invalid', bad);
    if (bad) {
      $('#caseName').focus();
      return;
    }

    const set = findSet(state.currentSetId);
    const item = {
      id: Date.now(),
      name,
      url: '',
      updated: '刚刚',
      steps: [],
    };
    set.cases.unshift(item);
    set.updated = '刚刚';
    closeModal($('#modalCase'));
    renderCases();
    openEditor(set, item);
  });

  /* ============================ 用例编辑 ============================ */

  const titleInput = $('#caseTitle');
  const caseUrlInput = $('#caseUrl');
  const stepList = $('#stepList');
  const saveState = $('#saveState');
  const saveBtn = $('#saveBtn');

  function openEditor(set, item) {
    state.currentSetId = set.id;
    state.editor = {
      setId: set.id,
      caseId: item.id,
      title: item.name,
      url: item.url || '',
      steps: item.steps.map((step) => ({ ...step })),
    };
    state.snapshot = JSON.stringify(state.editor);

    titleInput.value = state.editor.title;
    caseUrlInput.value = state.editor.url;
    $('#inheritUrl').textContent = set.url
      ? `留空则使用用例集地址：${set.url}`
      : '这个用例集还没填地址，运行前记得补上。';
    titleInput.classList.remove('invalid');
    caseUrlInput.classList.remove('invalid');

    renderEditorCrumbs(set, item);
    renderSteps();
    refreshDirty();
    showScreen('editor');
    setTimeout(() => titleInput.focus(), 80);
  }

  function renderEditorCrumbs(set, item) {
    $('#editorCrumbs').innerHTML = `
      <a href="#" data-crumb="home">首页</a>
      <span class="sep">/</span>
      <a href="#" data-crumb="sets">用例集管理</a>
      <span class="sep">/</span>
      <a href="#" data-crumb="set">${esc(set.name)}</a>
      <span class="sep">/</span>
      <span class="current" id="crumbCase">${esc(item.name)}</span>`;
  }

  $('#editorCrumbs').addEventListener('click', (event) => {
    const crumb = event.target.closest('[data-crumb]');
    if (!crumb) return;
    event.preventDefault();
    const target = crumb.dataset.crumb;
    attemptLeave(() => {
      if (target === 'home') {
        renderGreeting();
        showScreen('home');
      } else if (target === 'sets') {
        renderSets();
        showScreen('sets');
      } else {
        renderCases();
        showScreen('cases');
      }
    });
  });

  function renderSteps() {
    const steps = state.editor ? state.editor.steps : [];
    $('#stepCount').textContent = `${steps.length} 步`;

    stepList.innerHTML = steps.map((step, index) => `
      <div class="step-card" data-step-index="${index}">
        <div class="step-side">
          <span class="step-num">${index + 1}</span>
          <div class="step-tools">
            <button class="step-tool" data-step-act="up" ${index === 0 ? 'disabled' : ''} aria-label="上移第 ${index + 1} 步">
              <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><use href="#i-up"/></svg>
            </button>
            <button class="step-tool" data-step-act="down" ${index === steps.length - 1 ? 'disabled' : ''} aria-label="下移第 ${index + 1} 步">
              <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><use href="#i-dn"/></svg>
            </button>
            <button class="step-tool del" data-step-act="del" aria-label="删除第 ${index + 1} 步">
              <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><use href="#i-trash"/></svg>
            </button>
          </div>
        </div>
        <div class="step-fields">
          <div class="step-field">
            <label for="step-desc-${index}">步骤</label>
            <textarea id="step-desc-${index}" rows="1" data-step-field="desc" placeholder="这一步做什么">${esc(step.desc)}</textarea>
          </div>
          <div class="step-field">
            <label for="step-expect-${index}">预期</label>
            <textarea id="step-expect-${index}" rows="1" data-step-field="expect" placeholder="做完应该看到什么">${esc(step.expect)}</textarea>
          </div>
        </div>
      </div>`).join('');

    // 让文本域高度跟内容走
    requestAnimationFrame(() => {
      $$('textarea', stepList).forEach(autoGrow);
    });
  }

  function autoGrow(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = Math.max(44, textarea.scrollHeight) + 'px';
  }

  stepList.addEventListener('input', (event) => {
    const field = event.target.closest('[data-step-field]');
    if (!field) return;
    const card = field.closest('[data-step-index]');
    const index = Number(card.dataset.stepIndex);
    state.editor.steps[index][field.dataset.stepField] = field.value;
    field.classList.remove('invalid');
    autoGrow(field);
    refreshDirty();
  });

  stepList.addEventListener('click', (event) => {
    const action = event.target.closest('[data-step-act]');
    if (!action) return;
    const card = action.closest('[data-step-index]');
    const index = Number(card.dataset.stepIndex);

    if (action.dataset.stepAct === 'up' && index > 0) {
      [state.editor.steps[index - 1], state.editor.steps[index]] =
        [state.editor.steps[index], state.editor.steps[index - 1]];
      renderSteps();
      refreshDirty();
    }

    if (action.dataset.stepAct === 'down' && index < state.editor.steps.length - 1) {
      [state.editor.steps[index + 1], state.editor.steps[index]] =
        [state.editor.steps[index], state.editor.steps[index + 1]];
      renderSteps();
      refreshDirty();
    }

    if (action.dataset.stepAct === 'del') {
      const [removed] = state.editor.steps.splice(index, 1);
      renderSteps();
      refreshDirty();
      toast(`已删除第 ${index + 1} 步。`, {
        actionLabel: '撤销',
        duration: 5000,
        onAction: () => {
          state.editor.steps.splice(index, 0, removed);
          renderSteps();
          refreshDirty();
          toast('已恢复。');
        },
      });
    }
  });

  $('#addStep').addEventListener('click', () => {
    state.editor.steps.push({ desc: '', expect: '' });
    renderSteps();
    refreshDirty();
    const cards = $$('.step-card', stepList);
    const last = cards[cards.length - 1];
    if (last) {
      last.classList.add('pulse');
      last.scrollIntoView({ behavior: 'smooth', block: 'center' });
      const desc = $('[data-step-field="desc"]', last);
      if (desc) setTimeout(() => desc.focus(), 200);
    }
  });

  titleInput.addEventListener('input', () => {
    if (!state.editor) return;
    state.editor.title = titleInput.value;
    titleInput.classList.remove('invalid');
    const crumb = $('#crumbCase');
    if (crumb) crumb.textContent = titleInput.value.trim() || '未命名用例';
    refreshDirty();
  });

  caseUrlInput.addEventListener('input', () => {
    if (!state.editor) return;
    state.editor.url = caseUrlInput.value;
    caseUrlInput.classList.remove('invalid');
    refreshDirty();
  });

  function refreshDirty() {
    if (!state.editor) return;
    const dirty = isEditorDirty();
    saveState.classList.toggle('dirty', dirty);
    saveState.innerHTML = `<span class="dot"></span>${dirty ? '未保存' : '已保存'}`;
    saveBtn.disabled = !dirty;
  }

  function saveCase() {
    if (!state.editor) return;
    const title = state.editor.title.trim();
    if (!title) {
      titleInput.classList.add('invalid');
      toast('先给用例起个名字。');
      titleInput.focus();
      return;
    }

    const badIndex = state.editor.steps.findIndex((step) => !step.desc.trim());
    if (badIndex >= 0) {
      const card = stepList.querySelector(`[data-step-index="${badIndex}"]`);
      const field = card ? $('[data-step-field="desc"]', card) : null;
      if (field) {
        field.classList.add('invalid');
        field.focus();
        card.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      toast(`第 ${badIndex + 1} 步还没写步骤。`);
      return;
    }

    const set = findSet(state.editor.setId);
    const item = findCase(set, state.editor.caseId);
    if (!set || !item) return;

    item.name = title;
    item.url = state.editor.url.trim();
    item.steps = state.editor.steps.map((step) => ({ ...step }));
    item.updated = '刚刚';
    set.updated = '刚刚';

    state.snapshot = JSON.stringify(state.editor);
    refreshDirty();
    toast(`已保存 · ${nowTime()}`);
  }

  saveBtn.addEventListener('click', saveCase);

  document.addEventListener('keydown', (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 's') {
      if (currentScreen() === 'editor') {
        event.preventDefault();
        saveCase();
      }
    }
  });

  /* 删除当前用例 */
  const deleteCaseBtn = $('#deleteCaseBtn');
  if (deleteCaseBtn) {
    deleteCaseBtn.addEventListener('click', () => {
      if (!state.editor) return;
      const set = findSet(state.editor.setId);
      const item = findCase(set, state.editor.caseId);
      if (!set || !item) return;
      confirmDialog({
        title: `删除用例「${item.name}」？`,
        text: '删除后不可恢复。',
        onOk: () => {
          set.cases = set.cases.filter((entry) => entry.id !== item.id);
          set.updated = '刚刚';
          state.editor = null;
          state.snapshot = null;
          renderCases();
          showScreen('cases');
          toast('用例已删除。');
        },
      });
    });
  }

  window.addEventListener('beforeunload', (event) => {
    if (state.editor && isEditorDirty()) {
      event.preventDefault();
      event.returnValue = '';
    }
  });

  /* ============================ 初始化 ============================ */

  updateUserUI();
})();
