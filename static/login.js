/* 轻测 · 登录 / 注册
 * 调 /api/auth/login 与 /api/auth/register；成功后回 next 参数或 /home。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);

  function safeNext(value) {
    if (!value) return '/home';
    if (value.charAt(0) !== '/' || value.charAt(1) === '/') return '/home';
    if (/^\/login(\?|$)/.test(value)) return '/home';
    return value;
  }

  const nextUrl = safeNext(new URLSearchParams(location.search).get('next'));

  const panel = document.querySelector('.auth-form');
  const tabs = document.querySelector('.auth-tabs');
  const tabLogin = $('tabLogin');
  const tabRegister = $('tabRegister');
  const authTitle = $('authTitle');
  const authSub = $('authSub');
  const authError = $('authError');
  const authForm = $('authForm');
  const authSubmit = $('authSubmit');
  const authSubmitText = $('authSubmitText');
  const authSubmitHover = $('authSubmitHover');
  const switchWrap = $('authSwitchWrap');
  const usernameInput = $('loginUser');
  const passwordInput = $('loginPass');
  const confirmInput = $('regConfirm');
  const nicknameInput = $('regName');
  const errUser = $('errUser');
  const errPass = $('errPass');
  const errConfirm = $('errConfirm');

  const COPY = {
    login: {
      title: '欢迎回来',
      sub: '继续把该测的测完。',
      submit: '登录',
      switch: '还没有账号？<button type="button">注册一个</button>',
      loading: '正在登录…'
    },
    register: {
      title: '建个账号',
      sub: '30 秒，开始你的第一条用例。',
      submit: '创建账号',
      switch: '已经有账号？<button type="button">去登录</button>',
      loading: '正在创建…'
    }
  };

  let mode = 'login';
  let submitting = false;

  function switchText() {
    const copy = COPY[mode];
    authSubmitText.textContent = copy.submit;
    authSubmitHover.textContent = copy.submit;
    authSubmit.disabled = submitting;
  }

  function hideAuthError() {
    authError.classList.remove('show');
    authError.textContent = '';
  }

  function showAuthError(message) {
    authError.textContent = message;
    authError.classList.add('show');
  }

  function setFieldError(input, errorEl, message) {
    input.classList.toggle('invalid', Boolean(message));
    errorEl.textContent = message || '';
    errorEl.classList.toggle('show', Boolean(message));
  }

  function clearErrors() {
    hideAuthError();
    [errUser, errPass, errConfirm].forEach((el) => {
      el.classList.remove('show');
      el.textContent = '';
    });
    [usernameInput, passwordInput, confirmInput, nicknameInput].forEach((input) => {
      input.classList.remove('invalid');
    });
    if (!submitting) switchText();
  }

  function setMode(nextMode) {
    mode = nextMode;
    panel.dataset.mode = mode;
    tabs.dataset.active = mode;
    tabLogin.setAttribute('aria-selected', String(mode === 'login'));
    tabRegister.setAttribute('aria-selected', String(mode === 'register'));

    const copy = COPY[mode];
    authTitle.textContent = copy.title;
    authSub.textContent = copy.sub;
    passwordInput.setAttribute('autocomplete', mode === 'login' ? 'current-password' : 'new-password');
    confirmInput.setAttribute('autocomplete', 'new-password');

    switchWrap.innerHTML = copy.switch;
    const switchButton = switchWrap.querySelector('button');
    if (switchButton) {
      switchButton.addEventListener('click', () => {
        setMode(mode === 'login' ? 'register' : 'login');
        setTimeout(() => usernameInput.focus(), 50);
      });
    }

    // 切换时保留用户名、清空密码、清除错误
    passwordInput.value = '';
    confirmInput.value = '';
    nicknameInput.value = '';
    clearErrors();
    if (window.LiteChar) window.LiteChar.reset();
  }

  function setSubmitting(busy) {
    submitting = busy;
    authSubmit.disabled = busy;
    authSubmitText.textContent = busy ? COPY[mode].loading : COPY[mode].submit;
    authSubmitHover.textContent = COPY[mode].submit;
  }

  function validate() {
    let firstInvalid = null;
    const username = usernameInput.value.trim();

    let userMessage = '';
    if (!username) userMessage = '用户名不能为空';
    else if (username.length < 3) userMessage = '用户名至少 3 个字符';
    else if (!/^[A-Za-z0-9_]+$/.test(username)) userMessage = '用户名只能用字母、数字和下划线';
    setFieldError(usernameInput, errUser, userMessage);
    if (userMessage) firstInvalid = firstInvalid || usernameInput;

    let passMessage = '';
    if (!passwordInput.value) passMessage = '密码不能为空';
    else if (passwordInput.value.length < 6) passMessage = '密码至少 6 位';
    setFieldError(passwordInput, errPass, passMessage);
    if (passMessage) firstInvalid = firstInvalid || passwordInput;

    if (mode === 'register') {
      let confirmMessage = '';
      if (!confirmInput.value) confirmMessage = '再输一次密码';
      else if (confirmInput.value !== passwordInput.value) confirmMessage = '两次输入的密码不一样';
      setFieldError(confirmInput, errConfirm, confirmMessage);
      if (confirmMessage) firstInvalid = firstInvalid || confirmInput;
    }

    if (firstInvalid) {
      firstInvalid.focus();
      return false;
    }
    return true;
  }

  tabLogin.addEventListener('click', () => setMode('login'));
  tabRegister.addEventListener('click', () => setMode('register'));

  usernameInput.addEventListener('input', () => {
    setFieldError(usernameInput, errUser, '');
    hideAuthError();
  });

  passwordInput.addEventListener('input', () => {
    setFieldError(passwordInput, errPass, '');
    hideAuthError();
  });

  confirmInput.addEventListener('input', () => setFieldError(confirmInput, errConfirm, ''));
  nicknameInput.addEventListener('input', hideAuthError);

  // 失焦校验：只在已经填了内容时提示，避免一进页面就红一片
  usernameInput.addEventListener('blur', () => {
    const value = usernameInput.value.trim();
    if (!value) return;
    if (value.length < 3) setFieldError(usernameInput, errUser, '用户名至少 3 个字符');
    else if (!/^[A-Za-z0-9_]+$/.test(value)) setFieldError(usernameInput, errUser, '用户名只能用字母、数字和下划线');
  });

  passwordInput.addEventListener('blur', () => {
    if (!passwordInput.value) return;
    if (passwordInput.value.length < 6) setFieldError(passwordInput, errPass, '密码至少 6 位');
  });

  confirmInput.addEventListener('blur', () => {
    if (!confirmInput.value) return;
    if (confirmInput.value !== passwordInput.value) {
      setFieldError(confirmInput, errConfirm, '两次输入的密码不一样');
    }
  });

  authForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (submitting) return;
    hideAuthError();
    if (!validate()) return;

    const username = usernameInput.value.trim();
    const password = passwordInput.value;
    const nickname = nicknameInput.value.trim();

    setSubmitting(true);
    try {
      const endpoint = mode === 'login' ? '/api/auth/login' : '/api/auth/register';
      const body = mode === 'login'
        ? { username: username, password: password }
        : { username: username, password: password, nickname: nickname };

      await App.api(endpoint, { method: 'POST', body: body, skipAuthRedirect: true });

      if (window.LiteChar) window.LiteChar.celebrate();
      App.toast(mode === 'login' ? '登录成功，欢迎回来。' : '账号建好了，开始吧。');
      window.setTimeout(() => {
        location.href = nextUrl;
      }, 700);
    } catch (error) {
      const message = error.detail || error.message || '请求没有成功，再试一次。';
      showAuthError(message);
      if (mode === 'register' && message.indexOf('用户名') >= 0) {
        usernameInput.classList.add('invalid');
        usernameInput.focus();
      } else {
        passwordInput.classList.add('invalid');
        passwordInput.focus();
        passwordInput.select();
      }
      if (window.LiteChar) window.LiteChar.triggerError();
      setSubmitting(false);
    }
  });

  setMode('login');
})();
