(() => {
  const sidebar = document.getElementById('adminSidebar');
  const toggle = document.querySelector('[data-admin-toggle]');
  const backdrop = document.querySelector('.admin-backdrop');
  if (!sidebar || !toggle || !backdrop) return;
  const mobile = window.matchMedia('(max-width: 991px)');
  let previousFocus;
  function setOpen(open, restoreFocus = true) {
    document.body.classList.toggle('admin-menu-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    backdrop.hidden = !open;
    if (mobile.matches) sidebar.inert = !open;
    else sidebar.inert = false;
    if (open) { previousFocus = document.activeElement; sidebar.querySelector('a').focus(); }
    else if (restoreFocus && previousFocus) previousFocus.focus();
  }
  toggle.addEventListener('click', () => setOpen(!document.body.classList.contains('admin-menu-open')));
  document.querySelectorAll('[data-admin-close]').forEach(button => button.addEventListener('click', () => setOpen(false)));
  document.addEventListener('keydown', event => {
    if (!document.body.classList.contains('admin-menu-open')) return;
    if (event.key === 'Escape') { setOpen(false); return; }
    if (event.key !== 'Tab') return;
    const focusable = [...sidebar.querySelectorAll('a,button,summary')].filter(el => el.getClientRects().length && !el.disabled);
    const first = focusable[0], last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  });
  mobile.addEventListener('change', () => setOpen(false, false));
  setOpen(false, false);
})();
