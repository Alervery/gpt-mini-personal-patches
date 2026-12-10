// Loaded before the hosted application when building the IPv6-capable personal UI.
(() => {
  'use strict';
  const query = new URLSearchParams(location.search);
  const strict = query.get('transport') === 'ipv6';
  const state = window.__GPTMiniPersonalRoutes = {
    strict,
    mode: strict ? 'ipv6' : query.get('transport') || 'auto',
    config: null,
  };
  if (strict && location.protocol !== 'https:') {
    throw new Error('外网 IPv6 需要经过证书验证的 HTTPS 连接');
  }
  // Strict IPv6 never silently falls back to the author's relay.
  if (strict) {
    const nativeFetch = window.fetch.bind(window);
    window.fetch = (input, init = {}) => {
      const url = new URL(typeof input === 'string' || input instanceof URL ? String(input) : input.url, location.href);
      if (url.origin !== location.origin) return Promise.reject(new Error('外网 IPv6 仅允许直连当前电脑，不会回退中转'));
      return nativeFetch(input, {...init, redirect: 'error'});
    };
    const open = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function(method, url, ...args) {
      if (new URL(String(url), location.href).origin !== location.origin) throw new Error('外网 IPv6 禁止跨站中转请求');
      return open.call(this, method, url, ...args);
    };
    for (const key of ['WebSocket', 'EventSource']) {
      const Native = window[key];
      if (!Native) continue;
      window[key] = class extends Native {
        constructor(url, ...args) {
          const target = new URL(String(url), location.href);
          const origin = target.origin.replace(/^ws:/, 'http:').replace(/^wss:/, 'https:');
          if (origin !== location.origin) throw new Error('外网 IPv6 禁止跨站连接');
          super(url, ...args);
        }
      };
    }
  }

  function init() {
    const badge = document.getElementById('route-badge');
    if (!badge) return;
    const prefix = location.pathname.match(/^\/codex-mini-beta\/[^/]+/)?.[0] || '';
    let token = query.get('token') || '';
    if (!token) {
      try { token = decodeURIComponent(document.cookie.match(/(?:^|;\s*)codexMiniToken=([^;]+)/)?.[1] || ''); } catch {}
    }
    const panel = document.createElement('div');
    panel.id = 'personal-route-menu';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', '选择连接线路');
    panel.hidden = true;
    const title = document.createElement('strong');
    title.textContent = '连接线路'; panel.append(title);
    const notice = document.createElement('p');
    notice.setAttribute('role', 'status');
    const modes = [
      ['local', '本地', '同一 Wi-Fi 连接电脑'],
      ['relay', '外网中转', '通过现有外网中转连接'],
      ['ipv6', '外网 IPv6', '手机数据直接连接配置的电脑'],
    ];
    const buttons = new Map();
    for (const [mode, label, description] of modes) {
      const button = document.createElement('button');
      button.type = 'button'; button.dataset.transport = mode;
      const strong = document.createElement('strong'); strong.textContent = label;
      const small = document.createElement('small'); small.textContent = description;
      button.append(strong, small); button.disabled = true;
      button.addEventListener('click', () => {
        const entry = state.config?.[mode];
        if (!entry?.available || !token) return;
        const target = new URL(entry.baseUrl.replace(/\/+$/, '') + '/codex/foldable-ui');
        if (mode === 'ipv6' && target.protocol !== 'https:') return;
        target.searchParams.set('token', token);
        target.searchParams.set('transport', mode);
        location.assign(target.href);
      });
      buttons.set(mode, button); panel.append(button);
    }
    panel.append(notice); document.body.append(panel);
    function paint() {
      if (strict) {
        // A new direct-origin profile may inherit the upstream first-run hidden badge.
        // The explicitly selected IPv6 transport must keep its route control available.
        if (badge.hidden) badge.hidden = false;
        const text = document.getElementById('route-text');
        if (text && text.textContent !== '外网 IPv6') text.textContent = '外网 IPv6';
        const label = '当前线路：外网 IPv6 · 直接连接配置的电脑；点击选择线路';
        if (badge.getAttribute('aria-label') !== label) badge.setAttribute('aria-label', label);
        if (badge.title !== label) badge.title = label;
      }
      for (const [mode, button] of buttons) {
        const entry = state.config?.[mode];
        button.disabled = !entry?.available || !token;
        button.setAttribute('aria-pressed', String(state.mode === mode));
      }
    }
    let openedAt = 0;
    function show(event) {
      event.preventDefault(); event.stopImmediatePropagation();
      if (event.type === 'click' && Date.now() - openedAt < 400) return;
      panel.hidden = !panel.hidden; openedAt = Date.now(); paint();
    }
    badge.addEventListener('pointerdown', event => { event.preventDefault(); event.stopImmediatePropagation(); }, true);
    badge.addEventListener('pointerup', show, true);
    badge.addEventListener('click', show, true);
    document.addEventListener('click', event => { if (!panel.contains(event.target) && !badge.contains(event.target)) panel.hidden = true; });
    document.addEventListener('keydown', event => { if (event.key === 'Escape') panel.hidden = true; });
    new MutationObserver(paint).observe(badge, {attributes:true, childList:true, subtree:true});
    fetch(prefix + '/codex/personal-routes', {headers:{'x-mobile-typer-token':token}, cache:'no-store'})
      .then(response => { if (!response.ok) throw new Error('线路配置未就绪'); return response.json(); })
      .then(data => { state.config = data.routes; notice.textContent = data.routes?.ipv6?.available ? '外网 IPv6 不会自动回退到中转。' : '外网 IPv6 尚未启用：需要可用的 HTTPS 直连入口。'; paint(); })
      .catch(() => { notice.textContent = '线路配置暂未就绪，当前连接保持不变。'; });
    paint();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once:true});
  else init();
})();
