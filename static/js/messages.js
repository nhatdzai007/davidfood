// Customer <-> restaurant / chef conversation: send without reloading, poll for new messages every 3 s,
// show "đang soạn tin…" before an automatic answer, switch between auto-reply and a real person.
(() => {
  const shell = document.querySelector('[data-thread]');
  if (!shell) return;
  const list = shell.querySelector('[data-list]'), form = shell.querySelector('[data-form]'), box = form.querySelector('textarea');
  const typing = shell.querySelector('[data-typing]'), side = shell.dataset.side, partner = shell.dataset.partner;
  const csrf = form.querySelector('[name=csrfmiddlewaretoken]').value;
  let last = Number(shell.dataset.last) || 0, busy = false;

  const escape = s => s.replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const linkify = s => escape(s).replace(/(^|[^\w/.])(\/[a-z0-9][a-z0-9\-/]*\/)/g, '$1<a href="$2">$2</a>').replace(/\n/g, '<br>');
  const bottom = () => { list.scrollTop = list.scrollHeight; };

  function render(m) {
    if (list.querySelector(`[data-id="${m.id}"]`)) return;
    const li = document.createElement('li');
    li.className = `msg msg-${m.kind}${m.mine ? ' mine' : ''}`;
    li.dataset.id = m.id;
    if (m.kind === 'system') { li.innerHTML = `<p>${escape(m.body)}</p>`; }
    else {
      const who = m.kind === 'bot' ? `Trợ lý của ${escape(partner)} · ` : (m.kind === 'partner' && side === 'customer' ? `${escape(partner)} · ` : '');
      li.innerHTML = `<div class="msg-bubble">${m.kind === 'bot' ? '<span class="msg-tag">Tự động</span>' : ''}${linkify(m.body)}</div><time>${who}${m.time}</time>`;
    }
    list.appendChild(li);
    last = Math.max(last, m.id);
  }

  function applyState(data) {
    shell.querySelectorAll('[data-mode]').forEach(b => { b.hidden = b.dataset.mode === data.mode; });
    const label = shell.querySelector('[data-mode-label]');
    if (label) label.textContent = data.mode === 'auto' ? 'Trợ lý tự động đang trả lời'
      : (side === 'customer' ? 'Đang trò chuyện với người thật' : 'Bạn đang trả lời trực tiếp');
    const need = shell.querySelector('[data-need-human]');
    if (need) need.hidden = !data.needs_human;
  }

  // Automatic answers arrive with a short "typing" pause, like a person replying.
  async function show(messages) {
    for (const m of messages) {
      if (m.kind === 'bot' && !list.querySelector(`[data-id="${m.id}"]`)) {
        typing.hidden = false; bottom();
        await new Promise(r => setTimeout(r, Math.min(1600, 500 + m.body.length * 6)));
        typing.hidden = true;
      }
      render(m); bottom();
    }
    if (window.lucide) lucide.createIcons();
  }

  async function call(url, body) {
    const response = await fetch(url, {method: body ? 'POST' : 'GET', body, headers: {'Accept': 'application/json', 'X-CSRFToken': csrf}, credentials: 'same-origin'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Không gửi được tin nhắn.');
    return data;
  }

  async function send(text) {
    if (busy || !text.trim()) return;
    busy = true;
    const body = new FormData(); body.append('body', text); body.append('after', last); body.append('csrfmiddlewaretoken', csrf);
    box.value = ''; box.style.height = '';
    try {
      const data = await call(shell.dataset.send, body);
      applyState(data);
      await show(data.messages);
    } catch (error) {
      box.value = text;
      if (window.Swal) Swal.fire({icon: 'warning', text: error.message, confirmButtonColor: '#ff6b35'}); else alert(error.message);
    } finally { busy = false; box.focus(); }
  }

  async function poll() {
    if (busy || document.hidden) return;
    try { const data = await call(`${shell.dataset.poll}?after=${last}`); applyState(data); await show(data.messages); } catch { /* next poll */ }
  }

  form.addEventListener('submit', event => { event.preventDefault(); send(box.value); });
  box.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(box.value); } });
  box.addEventListener('input', () => { box.style.height = ''; box.style.height = Math.min(box.scrollHeight, 140) + 'px'; });
  shell.querySelectorAll('[data-quick] button').forEach(b => b.addEventListener('click', () => send(b.textContent)));
  shell.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', async () => {
    const body = new FormData(); body.append('mode', b.dataset.mode); body.append('after', last); body.append('csrfmiddlewaretoken', csrf);
    try { const data = await call(shell.dataset.modeUrl, body); applyState(data); await show(data.messages); } catch { /* keep the old state */ }
  }));
  bottom();
  if (matchMedia('(max-width: 600px)').matches) shell.scrollIntoView({block: 'start'});  // phone: the chat fills the screen
  setInterval(poll, 3000);
  document.addEventListener('visibilitychange', poll);
})();
