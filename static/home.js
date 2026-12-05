/* 轻测 · 首页
 * 问候语按服务器本地时间（Asia/Shanghai）分 5 段，带昵称；四张模块卡。
 */
(function () {
  'use strict';

  const App = window.App;
  const $ = (id) => document.getElementById(id);
  const WEEK = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];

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

  function renderGreeting(user) {
    const now = new Date();
    $('greetDate').textContent = (now.getMonth() + 1) + ' 月 ' + now.getDate() + ' 日 · ' + WEEK[now.getDay()];

    const copy = greetingFor(now.getHours(), now.getMinutes());
    $('greetText').textContent = copy.text;
    $('greetSub').textContent = copy.sub;

    const name = user ? (user.display_name || user.nickname || user.username || '同学') : '同学';
    $('greetName').textContent = name;
  }

  function bindSoonCards() {
    const cards = Array.prototype.slice.call(document.querySelectorAll('[data-soon]'));
    cards.forEach((card) => {
      const hint = card.dataset.soon;
      card.addEventListener('click', () => App.toast(hint));
      card.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          App.toast(hint);
        }
      });
    });
  }

  async function loadLoginStateSummary() {
    try {
      const data = await App.api('/api/login-states');
      const items = data && Array.isArray(data.items) ? data.items : [];
      const count = data && data.count !== undefined ? data.count : items.length;
      const defaultItem = items.find((item) => item.is_default);
      $('loginStateSub').textContent = '保存一次登录，用例按需复用 Cookie / localStorage。';
      if (!count) {
        $('loginStateMeta').textContent = '还没有保存登录态';
        return;
      }
      $('loginStateMeta').textContent = '已保存 ' + count + ' 套' +
        (defaultItem && defaultItem.name ? ' · 默认：' + defaultItem.name : '');
    } catch (error) {
      $('loginStateMeta').textContent = '';
      $('loginStateSub').textContent = '保存一次登录，用例自动复用。';
    }
  }

  async function init() {
    bindSoonCards();
    renderGreeting(null);

    const data = await App.initAppPage();
    if (!data) return;
    renderGreeting(data.user || null);
    loadLoginStateSummary();

    if (data.user) {
      document.title = '你好，' + (data.user.display_name || data.user.username) + ' · 轻测';
    }
  }

  init();
})();
