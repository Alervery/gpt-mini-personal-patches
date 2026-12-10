(() => {
  'use strict';
  const menu = document.getElementById('thread-menu');
  const topbar = document.querySelector('.app > .topbar');
  const app = document.querySelector('.app');
  if (!menu || !topbar || !app) return;
  // Native question sheets must escape the toolbar's stacking context.
  for (const id of ['approval-plan-scrim', 'approval-sheet']) {
    const dialog = document.getElementById(id);
    if (dialog) document.body.append(dialog);
  }
  const media = matchMedia('(min-width:600px) and (min-height:480px)');
  const widthKey = 'gptMini.foldableSidebarRatio.v1';
  let ratio = 0.5;
  try { const saved = Number(localStorage.getItem(widthKey)); if (saved > 0 && saved < 1) ratio = saved; } catch {}
  let activePointer = null;
  let wide = false;
  let frame = 0;
  let modeInitialized = false;

  const toggle = document.createElement('button');
  toggle.id = 'fold-sidebar-toggle';
  toggle.type = 'button';
  toggle.className = 'fold-sidebar-toggle';
  toggle.setAttribute('aria-label', '开关项目侧栏');
  toggle.setAttribute('aria-controls', 'thread-menu');
  toggle.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M10 4v16M6.5 9h0M6.5 13h0"/></svg>';
  topbar.prepend(toggle);

  const heading = document.createElement('div');
  heading.className = 'fold-sidebar-heading';
  const label = document.createElement('span');
  label.textContent = '项目与会话';
  const reset = document.createElement('button');
  reset.type = 'button'; reset.textContent = '1 : 1';
  reset.setAttribute('aria-label', '恢复左右各一半');
  const close = document.createElement('button');
  close.type = 'button'; close.textContent = '×';
  close.setAttribute('aria-label', '关闭项目侧栏');
  heading.append(label, reset, close);
  app.append(heading);

  const divider = document.createElement('div');
  divider.id = 'fold-sidebar-divider';
  divider.setAttribute('role', 'separator');
  divider.setAttribute('aria-label', '拖动调整项目与聊天宽度');
  divider.setAttribute('aria-orientation', 'vertical');
  divider.setAttribute('aria-valuemin', '25');
  divider.setAttribute('aria-valuemax', '75');
  divider.tabIndex = 0;
  app.append(divider);

  function save() { try { localStorage.setItem(widthKey, String(ratio)); } catch {} }
  function setWidth(next, fromUser = false) {
    const width = document.documentElement.clientWidth;
    const min = Math.max(220, width * 0.25);
    const max = width - Math.max(260, width * 0.25);
    const pixels = Math.max(min, Math.min(max, width * next));
    const displayedRatio = pixels / width;
    if (fromUser) ratio = displayedRatio;
    document.body.style.setProperty('--fold-sidebar-width', `${pixels}px`);
    divider.setAttribute('aria-valuenow', String(Math.round(displayedRatio * 100)));
    divider.setAttribute('aria-valuetext', `项目 ${Math.round(displayedRatio * 100)}%，聊天 ${Math.round((1-displayedRatio) * 100)}%`);
  }
  function sync() {
    frame = 0;
    const open = wide && menu.classList.contains('is-open');
    document.body.classList.toggle('fold-sidebar-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    heading.hidden = !open;
    divider.hidden = !open;
    if (wide) {
      const bottom = topbar.getBoundingClientRect().bottom;
      document.body.style.setProperty('--fold-sidebar-top', `${Math.max(60, bottom + 8)}px`);
      setWidth(ratio);
    }
    const composer = document.querySelector('.app > .composer-shell');
    if (composer) {
      const box = composer.getBoundingClientRect();
      const viewport = document.documentElement.clientHeight;
      const top = Math.max(0, topbar.getBoundingClientRect().bottom + 8);
      document.body.style.setProperty('--personal-question-bottom', `${Math.max(12, viewport - box.top + 8)}px`);
      document.body.style.setProperty('--personal-question-max-height', `${Math.max(150, box.top - top - 16)}px`);
    }
  }
  function schedule() { if (!frame) frame = requestAnimationFrame(sync); }
  function changeMode() {
    const entering = !wide && media.matches;
    const leaving = !media.matches && (wide || !modeInitialized);
    wide = media.matches;
    window.__gptMiniFoldableSidebarActive = wide;
    document.body.classList.toggle('mini-foldable', wide);
    if (leaving) {
      // The outer display should reveal the existing conversation immediately.
      menu.classList.remove('is-open', 'is-closing', 'is-swiping');
      document.getElementById('thread-menu-scrim')?.classList.remove('is-open', 'is-visible');
      document.body.classList.remove('fold-sidebar-dragging');
      activePointer = null;
    }
    if (entering) {
      document.body.classList.remove('desktop-thread-rail-collapsed');
      menu.classList.remove('is-closing', 'is-swiping');
      menu.classList.add('is-open');
    }
    modeInitialized = true;
    sync();
  }
  function toggleMenu(event) {
    event.preventDefault(); event.stopPropagation();
    if (window.__gptMiniFoldToggle) window.__gptMiniFoldToggle();
    else menu.classList.toggle('is-open');
    sync();
  }
  toggle.addEventListener('click', toggleMenu);
  close.addEventListener('click', toggleMenu);
  reset.addEventListener('click', event => { event.stopPropagation(); setWidth(0.5, true); save(); });
  heading.addEventListener('click', event => event.stopPropagation());

  divider.addEventListener('pointerdown', event => {
    if (!wide || event.button > 0) return;
    event.preventDefault(); event.stopImmediatePropagation();
    activePointer = event.pointerId;
    divider.setPointerCapture(event.pointerId);
    document.body.classList.add('fold-sidebar-dragging');
  });
  divider.addEventListener('pointermove', event => {
    if (event.pointerId !== activePointer) return;
    event.preventDefault(); event.stopPropagation();
    setWidth(event.clientX / document.documentElement.clientWidth, true);
  });
  function finish(event) {
    if (event.pointerId !== activePointer) return;
    activePointer = null;
    document.body.classList.remove('fold-sidebar-dragging');
    save();
  }
  divider.addEventListener('pointerup', finish);
  divider.addEventListener('pointercancel', finish);
  divider.addEventListener('lostpointercapture', finish);
  divider.addEventListener('click', event => event.stopPropagation());
  divider.addEventListener('dblclick', () => { setWidth(0.5, true); save(); });
  divider.addEventListener('keydown', event => {
    if (!['ArrowLeft','ArrowRight','Home'].includes(event.key)) return;
    event.preventDefault();
    setWidth(event.key === 'Home' ? 0.5 : ratio + (event.key === 'ArrowRight' ? 0.02 : -0.02), true); save();
  });
  new MutationObserver(schedule).observe(menu, {attributes:true, attributeFilter:['class']});
  new ResizeObserver(schedule).observe(topbar);
  const composer = document.querySelector('.app > .composer-shell');
  if (composer) new ResizeObserver(schedule).observe(composer);
  const question = document.getElementById('approval-sheet');
  if (question) new MutationObserver(schedule).observe(question,{attributes:true,attributeFilter:['class','data-kind']});
  media.addEventListener('change', changeMode);
  window.addEventListener('resize', schedule);
  window.visualViewport?.addEventListener('resize', schedule);
  changeMode();
})();
