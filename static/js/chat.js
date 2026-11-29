(() => {
  const roots = document.querySelectorAll('[data-chat]');
  if (!roots.length) return;
  const WELCOME = 'Chào bạn 👋 Mình là **trợ lý DavidFood**. Bạn cứ kể mình nghe: ăn mấy người, ngân sách bao nhiêu, thích vị gì hay cần tránh món gì – mình chọn món, tìm đầu bếp hoặc chỉ cách đặt nhóm giúp bạn nhé!';
  const HEALTH_EVERY = 60000, HINT_AFTER = 15;
  // Customers only need to know the assistant answers; the technical state is shown to admins.
  const HEALTH_LABEL = document.body.dataset.role === 'admin' ? {
    checking: 'Đang kiểm tra trợ lý AI…', ok: 'Trợ lý AI sẵn sàng', down: 'Máy chủ AI chưa chạy · đang trả lời tự động',
    rules: 'Trả lời tự động theo dữ liệu DavidFood', unknown: 'Chưa kiểm tra được máy chủ AI',
    login: 'Trợ lý AI tạm nghỉ · đang trả lời tự động',
  } : {
    checking: 'Trợ lý DavidFood', ok: 'Trợ lý DavidFood · sẵn sàng', down: 'Trợ lý DavidFood · trả lời nhanh',
    rules: 'Trợ lý DavidFood · trả lời nhanh', unknown: 'Trợ lý DavidFood', login: 'Trợ lý DavidFood · trả lời nhanh',
  };
  const REPLAY_NOTICE = 'Câu này được trả lời tự động (trợ lý AI tạm nghỉ lúc đó).';
  const sheet = window.matchMedia('(max-width: 600px)');  // the floating panel is a full-screen sheet here
  const fmt = n => Number(n || 0).toLocaleString('vi-VN');
  const coarse = window.matchMedia('(pointer: coarse)');
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');

  // ---- minimal, safe Markdown: links are matched on the raw text, then label and href are escaped separately ----
  const LINK = /\[([^\]\n]{1,200})\]\((\/(?!\/)[A-Za-z0-9\-._~/?=&%#+]*)\)/g;
  function escapeHtml(s) { return s.replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c])); }
  function emphasis(s) {
    return escapeHtml(s).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em>$2</em>');
  }
  function inline(s) {
    s = s.replace(/\*\*(\[[^\]\n]{1,196}\])(\([^)\s]*\))\*\*/g, (_, label, href) => `[**${label.slice(1, -1)}**]${href}`);  // **[Tên](/x/)** → bold link
    let out = '', last = 0, m;
    LINK.lastIndex = 0;
    while ((m = LINK.exec(s))) {
      out += emphasis(s.slice(last, m.index)) + `<a href="${escapeHtml(m[2])}">${emphasis(m[1])}</a>`;
      last = m.index + m[0].length;
    }
    return out + emphasis(s.slice(last));
  }
  function renderMarkdown(text) {
    const out = [];
    let list = null;
    for (const raw of text.split('\n')) {
      const line = raw.trim();
      const item = line.match(/^(?:[-*•]|\d+\.)\s+(.*)$/);
      if (item) { (list = list || []).push(`<li>${inline(item[1])}</li>`); continue; }
      if (list) { out.push(`<ul>${list.join('')}</ul>`); list = null; }
      if (line) out.push(`<p>${inline(line)}</p>`);
    }
    if (list) out.push(`<ul>${list.join('')}</ul>`);
    return out.join('');
  }
  const icons = () => { if (window.lucide) lucide.createIcons(); };

  // ---- the visitor's current position, shared site-wide by geo.js (rounded ~100 m); sent with each message only ----
  const savedLocation = () => window.DavidGeo.current();
  // Resolves {loc} or {reason}; see geo.js for the high-accuracy → Wi-Fi fallback.
  async function locate(onRetry) {
    try {
      await window.DavidGeo.locate({onRetry});
      return {loc: savedLocation()};
    } catch (error) { return {reason: error?.reason || 'timeout'}; }
  }

  roots.forEach(root => {
    const log = root.querySelector('[data-chat-log]');
    const form = root.querySelector('[data-chat-form]');
    const input = form.querySelector('textarea');
    const send = form.querySelector('.chat-send');
    const chips = root.querySelector('[data-chat-chips]');
    const jump = root.querySelector('[data-chat-jump]');
    const newButton = root.querySelector('[data-chat-new]');
    const dot = root.querySelector('[data-chat-dot]');
    const healthText = root.querySelector('[data-chat-health-text]');
    const csrf = root.dataset.csrf;
    const enabled = root.dataset.enabled === 'yes';
    const locButton = root.querySelector('[data-chat-loc]');
    let busy = false, loaded = false, generation = 0, gps = null, backend = root.dataset.backend || '';

    // ---- health dot: green = AI ready, red = AI server down (rule answers), grey = checking / rules mode ----
    let healthTimer = null, healthPending = false;
    function showHealth(state) {
      if (!dot || dot.dataset.state === state) return;  // aria-live: announce changes only
      dot.dataset.state = state;
      healthText.textContent = HEALTH_LABEL[state];
    }
    async function checkHealth() {
      if (!root.dataset.health || healthPending || document.hidden) return;
      healthPending = true;
      if (!['ok', 'down', 'login'].includes(dot.dataset.state)) showHealth('checking');
      try {
        const res = await fetch(root.dataset.health, {headers: {'Accept': 'application/json'}, credentials: 'same-origin', cache: 'no-store'});
        const data = await res.json();
        if (data.backend) backend = data.backend;
        showHealth(data.backend === 'rules' ? 'rules' : data.ok ? 'ok' : data.reason === 'not_logged_in' ? 'login' : 'down');
      } catch { showHealth('unknown'); }
      healthPending = false;
    }
    function watchHealth(on) {
      clearInterval(healthTimer); healthTimer = null;
      if (on && root.dataset.health) { checkHealth(); healthTimer = setInterval(checkHealth, HEALTH_EVERY); }
    }
    document.addEventListener('visibilitychange', () => { if (!document.hidden && healthTimer) checkHealth(); });

    function showLocation(loc) {
      gps = loc;
      locButton.classList.toggle('active', Boolean(loc));
      locButton.setAttribute('aria-pressed', loc ? 'true' : 'false');
      locButton.title = loc ? 'Đang dùng vị trí của bạn – bấm để tắt' : 'Chia sẻ vị trí để tìm quán gần bạn';
    }
    async function askLocation() {
      locButton.disabled = true;
      locButton.classList.add('is-locating');
      let waiting = null;
      const {loc, reason} = await locate(() => { waiting = renderAssistant(window.DavidGeo.RETRY_TEXT); });
      waiting?.remove();
      locButton.disabled = false;
      locButton.classList.remove('is-locating');
      showLocation(loc || null);
      if (loc) {
        renderAssistant('Đã nhận vị trí của bạn 📍 Vị trí (làm tròn khoảng 100 m) chỉ gửi kèm tin nhắn để tìm quán gần bạn; '
                        + 'DavidFood không lưu tọa độ, cuộc trò chuyện chỉ ghi lại tên các quán mình gợi ý.',
                        [{type: 'map', center: [loc.lat, loc.lng], label: 'vị trí của bạn', places: [], map_page: '/ban-do-quanh-day/'}]);
      } else {
        renderAssistant(`Mình chưa lấy được vị trí. ${window.DavidGeo.explain(reason)} Hoặc mở [bản đồ Quanh đây](/ban-do-quanh-day/) để tự chọn vị trí.`);
      }
      return loc || null;
    }
    locButton.addEventListener('click', () => {
      if (gps) {
        window.DavidGeo.forget();
        renderAssistant('Đã tắt chia sẻ vị trí.');
      } else askLocation();
    });
    // The site locates the visitor on every visit (geo.js); follow it, including a position that arrives after load.
    const shared = savedLocation();
    if (shared) showLocation(shared);
    window.addEventListener('davidfood:location', event => showLocation(event.detail));

    // ---- scrolling: follow new text only while the reader is at the bottom; otherwise offer a jump button ----
    let stick = true;
    const nearBottom = () => log.scrollHeight - log.scrollTop - log.clientHeight < 60;
    function scroll(force) {
      if (force) stick = true;
      if (stick) log.scrollTop = log.scrollHeight;
      jump.hidden = nearBottom();
    }
    log.addEventListener('scroll', () => { stick = nearBottom(); jump.hidden = stick; }, {passive: true});
    jump.addEventListener('click', () => {
      stick = true;
      log.scrollTo({top: log.scrollHeight, behavior: calm.matches ? 'auto' : 'smooth'});
    });

    function bubble(role, html) {
      const el = document.createElement('div');
      el.className = `chat-msg ${role}`;
      el.innerHTML = role === 'assistant'
        ? `<span class="chat-msg-avatar" aria-hidden="true"><i data-lucide="chef-hat"></i></span><div class="chat-msg-body"><div class="chat-bubble">${html}</div></div>`
        : `<div class="chat-bubble">${html}</div>`;
      log.appendChild(el);
      scroll(role === 'user');
      return el;
    }
    const bodyOf = el => el.querySelector('.chat-msg-body') || el;
    function userBubble(text) { const el = bubble('user', ''); el.querySelector('.chat-bubble').textContent = text; return el; }
    function syncSend() { send.disabled = busy || !input.value.trim(); }
    function setBusy(state) {
      busy = state;
      root.classList.toggle('is-busy', state);
      log.setAttribute('aria-busy', state ? 'true' : 'false');
      newButton.disabled = state;
      chips.querySelectorAll('button').forEach(b => { b.disabled = state; });
      syncSend();
    }

    // token count of one AI answer, in the corner of its bubble
    function usageBadge(el, usage) {
      if (!usage || !usage.total_tokens) return;
      const meta = document.createElement('div');
      meta.className = 'chat-meta';
      const badge = document.createElement('span');
      badge.className = 'chat-usage';
      badge.textContent = `${fmt(usage.total_tokens)} token`;
      badge.title = `Câu hỏi + dữ liệu: ${fmt(usage.prompt_tokens)} token · Trả lời: ${fmt(usage.completion_tokens)} token`;
      badge.setAttribute('aria-label', `${fmt(usage.total_tokens)} token (${badge.title})`);
      meta.append(badge);
      el.querySelector('.chat-bubble').append(meta);
    }
    function noticeStrip(text, detail, replayed) {
      const strip = document.createElement('div');
      strip.className = replayed ? 'chat-notice is-past' : 'chat-notice';
      strip.innerHTML = replayed ? '<i data-lucide="info"></i>' : '<i data-lucide="triangle-alert"></i>';
      const span = document.createElement('span');
      span.textContent = text;
      strip.append(span);
      if (detail) {  // staff only: what to fix on the server
        const small = document.createElement('small');
        small.className = 'chat-notice-detail';
        small.textContent = detail;
        span.append(small);
      }
      return strip;
    }

    function cartRequest(action, replace) {
      const body = new FormData();
      body.append('csrfmiddlewaretoken', csrf);
      body.append('quantity', action.quantity);
      if (action.person) body.append('person', action.person);
      if (action.note) body.append('note', action.note);
      if (replace) body.append('replace', 'yes');
      return fetch(action.post_url, {method: 'POST', body, credentials: 'same-origin', headers: {'Accept': 'application/json'}});
    }

    function actionCard(action, historical) {
      const card = document.createElement('div');
      card.className = 'chat-action';
      const title = document.createElement('a');
      title.href = action.url; title.textContent = action.name; title.className = 'chat-action-title';
      const meta = document.createElement('small');
      meta.textContent = [action.restaurant, `${action.quantity} × ${action.price}`, action.person ? `Phần của ${action.person}` : ''].filter(Boolean).join(' · ');
      const result = document.createElement('small');
      result.className = 'chat-action-result';
      card.append(title, meta);
      if (historical) {  // replayed from history: never offer the same add-to-cart button twice
        const view = document.createElement('a');
        view.href = action.url; view.className = 'chat-action-link'; view.textContent = 'Xem món';
        card.append(view);
        return card;
      }
      const btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'btn btn-primary btn-sm';
      btn.innerHTML = '<i data-lucide="shopping-bag"></i> Thêm vào giỏ';
      const done = count => {
        result.innerHTML = 'Đã thêm vào giỏ ✓ <a href="/gio-hang/">Xem giỏ hàng</a>';
        const badge = document.querySelector('.cart-link b');
        if (badge && Number.isFinite(count)) badge.textContent = count;
        card.querySelectorAll('button').forEach(b => b.remove());
      };
      async function add(replace) {
        card.querySelectorAll('button').forEach(b => { b.disabled = true; });
        try {
          const res = await cartRequest(action, replace);
          const type = res.headers.get('Content-Type') || '';
          if (res.redirected && new URL(res.url).pathname.includes('dang-nhap')) {
            result.innerHTML = 'Bạn cần <a href="/tai-khoan/dang-nhap/">đăng nhập</a> bằng tài khoản khách hàng để đặt món.';
          } else if (res.status === 403) {
            result.textContent = 'Tài khoản này không đặt món được (chỉ tài khoản khách hàng), hoặc phiên đã hết hạn – bạn tải lại trang nhé.';
          } else if (type.includes('application/json')) {
            const data = await res.json();
            if (data.ok) { done(data.cart_count); return; }
            result.textContent = data.error || 'Chưa thêm được món này.';
            if (data.need_replace && !card.querySelector('[data-replace]')) {
              const again = document.createElement('button');
              again.type = 'button'; again.className = 'btn btn-outline btn-sm'; again.dataset.replace = '1';
              again.textContent = 'Thay giỏ bằng món này';
              again.addEventListener('click', () => add(true));
              card.insertBefore(again, result);
            }
          } else {
            result.innerHTML = `Chưa thêm được. <a href="${escapeHtml(action.url)}">Mở trang món</a>`;
          }
        } catch { result.textContent = 'Mất kết nối, bạn thử lại nhé.'; }
        card.querySelectorAll('button').forEach(b => { b.disabled = false; });
      }
      btn.addEventListener('click', () => add(false));
      card.append(btn, result);
      return card;
    }

    // ---- mini map inside a chat bubble (Leaflet is loaded on demand, only when a map is shown) ----
    let leafletLoading = null;
    function loadLeaflet() {
      if (window.L) return Promise.resolve();
      if (!leafletLoading) {
        leafletLoading = new Promise((resolve, reject) => {
          const css = document.createElement('link');
          css.rel = 'stylesheet'; css.href = root.dataset.leafletCss;
          const js = document.createElement('script');
          js.src = root.dataset.leafletJs; js.onload = resolve; js.onerror = reject;
          document.head.append(css, js);
        });
      }
      return leafletLoading;
    }
    const miniMaps = new Set();
    function dropMaps(scope) {  // free Leaflet maps whose bubbles are being removed
      scope.querySelectorAll('.chat-map').forEach(card => { card._map?.remove(); miniMaps.delete(card._map); card._observer?.disconnect(); card.remove(); });
    }
    const PIN = {restaurant: ['🍽️', '#ff6b35'], fast_food: ['🍔', '#e0a100'], cafe: ['☕', '#8a5a3c'], food_court: ['🥘', '#8051c9'], ice_cream: ['🍦', '#e2508f']};
    function mapCard(action) {
      const card = document.createElement('div');
      card.className = 'chat-map';
      const box = document.createElement('div');
      box.className = 'chat-map-canvas';
      box.setAttribute('role', 'img');
      box.setAttribute('aria-label', `Bản đồ ${action.places?.length || 0} quán quanh ${action.label || 'bạn'}`);
      const link = document.createElement('a');
      link.href = action.map_page || '/ban-do-quanh-day/'; link.className = 'chat-map-link'; link.textContent = 'Mở bản đồ lớn ↗';
      card.append(box, link);
      loadLeaflet().then(() => {
        const [lat, lng] = action.center;
        const m = L.map(box, {zoomControl: false, attributionControl: false, scrollWheelZoom: false, dragging: !L.Browser.mobile}).setView([lat, lng], 15);
        L.control.attribution({prefix: false}).addTo(m);
        window.addBaseTiles(m);
        L.marker([lat, lng], {icon: L.divIcon({className: '', html: '<span class="nb-me"><i></i></span>', iconSize: [22, 22], iconAnchor: [11, 11]})}).addTo(m);
        const points = [[lat, lng]];
        (action.places || []).forEach(p => {
          const [emoji, color] = PIN[p.kind] || PIN.restaurant;
          L.marker([p.lat, p.lng], {title: p.name, icon: L.divIcon({className: '', iconSize: [30, 36], iconAnchor: [15, 34],
            html: `<span class="nb-pin" style="--c:${color};width:30px;height:30px"><b style="font-size:13px">${emoji}</b></span>`})})
            .bindTooltip(Object.assign(document.createElement('span'), {  // text node: place names come from OpenStreetMap
              textContent: `${p.name} · ${p.distance < 1 ? Math.round(p.distance * 1000) + ' m' : p.distance.toFixed(1).replace(/\.0$/, '') + ' km'}`})).addTo(m);
          points.push([p.lat, p.lng]);
        });
        if (points.length > 1) m.fitBounds(points, {padding: [24, 24], maxZoom: 16});
        card._map = m; miniMaps.add(m);
        // the chat panel may be closed (zero size) when the map is drawn: resize it once it becomes visible
        if (window.ResizeObserver) { card._observer = new ResizeObserver(() => m.invalidateSize()); card._observer.observe(box); }
        setTimeout(() => m.invalidateSize(), 80);
      }).catch(() => { box.textContent = 'Không tải được bản đồ.'; });
      return card;
    }
    const renderAction = (a, historical) => (a.type === 'map' ? mapCard(a) : actionCard(a, historical));

    function renderAssistant(text, actions, historical, usage) {
      const el = bubble('assistant', renderMarkdown(text || ''));
      usageBadge(el, usage);
      (actions || []).forEach(a => bodyOf(el).appendChild(renderAction(a, historical)));
      icons();
      scroll();
      return el;
    }

    // welcome bubble + quick questions laid out right under it (moved into the log)
    function welcome(note) {
      renderAssistant(note ? `${note}\n\n${WELCOME}` : WELCOME);
      log.appendChild(chips);
      chips.hidden = !enabled;
    }

    function startFresh(note) {
      generation += 1;
      dropMaps(log);
      log.innerHTML = '';
      welcome(note);
      scroll(true);
    }

    async function load() {
      if (loaded) return;
      loaded = true;
      if (!enabled) {
        renderAssistant('Trợ lý tư vấn đang tạm nghỉ. Bạn vẫn có thể dùng bộ lọc **Gợi ý thông minh** nhé!');
        form.hidden = true; chips.hidden = true;
        return;
      }
      welcome();
      const gen = generation;
      setBusy(true);  // no sending until the old transcript is in place, so messages never appear out of order
      try {
        const res = await fetch(root.dataset.history, {headers: {'Accept': 'application/json'}, credentials: 'same-origin'});
        const data = await res.json();
        if (data.backend) backend = data.backend;
        if (gen === generation) {
          data.transcript.forEach(m => {
            if (m.role === 'user') { userBubble(m.text); return; }
            const el = renderAssistant(m.text, m.actions, true, m.usage);
            if (m.mode === 'rules' && (m.notice || backend === 'local')) {  // AI fallback answer: keep it recognisable
              el.querySelector('.chat-bubble').append(noticeStrip(REPLAY_NOTICE, '', true));
              icons();
            }
          });
          if (data.transcript.length) chips.hidden = true;
        }
      } catch { /* history is a convenience; the chat still works without it */ }
      setBusy(false);
      scroll(true);
    }

    async function reset(note) {
      try { await fetch(root.dataset.reset, {method: 'POST', credentials: 'same-origin', headers: {'X-CSRFToken': csrf}}); } catch { /* start fresh locally anyway */ }
      startFresh(note);
    }

    async function ask(text) {
      if (busy || !text.trim()) return;
      chips.hidden = true;
      userBubble(text.trim());
      input.value = ''; input.style.height = '';
      setBusy(true);
      const el = bubble('assistant', '<div class="chat-content"></div>'
        + '<div class="chat-status-line"><span class="chat-typing" aria-hidden="true"><i></i><i></i><i></i></span>'
        + '<span class="chat-status">Đang suy nghĩ…</span><span class="chat-elapsed" aria-hidden="true"></span></div>'
        + '<small class="chat-hint" hidden>Trợ lý AI thường cần 10–60 giây, bạn chờ chút nhé.</small>');
      icons();
      const box = el.querySelector('.chat-bubble');
      const content = el.querySelector('.chat-content');
      const statusLine = el.querySelector('.chat-status-line');
      const status = el.querySelector('.chat-status');
      const elapsed = el.querySelector('.chat-elapsed');
      const hint = el.querySelector('.chat-hint');
      let acc = '', stepStart = 0, resetAfter = false, slow = backend === 'local';
      const loc = gps || savedLocation();  // the map page may have shared a position since this chat opened
      const started = Date.now();
      const tick = () => {  // live counter while the (non-streaming) AI server is thinking
        const secs = Math.floor((Date.now() - started) / 1000);
        elapsed.textContent = secs >= 2 && !statusLine.hidden ? `${secs} giây` : '';
        const showHint = slow && secs >= HINT_AFTER && !statusLine.hidden;
        if (hint.hidden === showHint) { hint.hidden = !showHint; scroll(); }
      };
      const timer = setInterval(tick, 1000);
      const showStatus = text => {  // keep-alive events repeat the same text: rewrite only on change (aria-live)
        if (status.textContent !== text) status.textContent = text;
        statusLine.hidden = false; tick(); scroll();
      };
      const paint = () => { content.innerHTML = renderMarkdown(acc); scroll(); };
      const begin = () => { statusLine.hidden = true; hint.hidden = true; };
      const handle = event => {
        if (event.type === 'status') { if (event.waiting != null) slow = true; showStatus(event.text); }
        else if (event.type === 'step') stepStart = acc.length;
        else if (event.type === 'delta') { begin(); acc += event.text; paint(); }
        else if (event.type === 'reset_step') { acc = acc.slice(0, stepStart); paint(); }
        else if (event.type === 'action') { begin(); bodyOf(el).appendChild(renderAction(event.action)); icons(); scroll(); }
        else if (event.type === 'reset_turn') { begin(); acc = event.text; paint(); el.querySelectorAll('.chat-action').forEach(a => a.remove()); dropMaps(el); }
        else if (event.type === 'error') { begin(); acc += (acc ? '\n\n' : '') + event.text; paint(); el.classList.add('error'); }
        else if (event.type === 'notice') {  // AI server unavailable: the rule answer above still holds real data
          box.insertBefore(noticeStrip(event.text, event.detail), statusLine);
          icons(); scroll();
          if (event.kind === 'not_running') showHealth('down');
          else if (event.kind === 'not_logged_in') showHealth('login');
          checkHealth();  // /api/health keeps reporting a missing login, so this never flips the dot back to green
        } else if (event.type === 'done') {
          usageBadge(el, event.usage);
          if (event.mode === 'llm' && dot?.dataset.state !== 'ok') checkHealth();
          if (event.turns_left <= 3) {
            const note = document.createElement('small'); note.className = 'chat-note';
            note.textContent = event.turns_left ? `Còn ${event.turns_left} lượt trong cuộc trò chuyện này.` : 'Lượt sau mình sẽ bắt đầu cuộc trò chuyện mới.';
            bodyOf(el).appendChild(note);
          }
          scroll();
        }
      };
      try {
        const res = await fetch(root.dataset.send, {
          method: 'POST', credentials: 'same-origin',
          headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf, 'Accept': 'text/event-stream'},
          body: JSON.stringify({message: text.trim(), page: window.location.pathname,
                                location: loc ? {lat: loc.lat, lng: loc.lng} : null}),
        });
        if (!res.ok) {
          let message = res.status === 403 ? 'Phiên làm việc đã hết hạn, bạn tải lại trang nhé.' : 'Trợ lý đang bận, bạn thử lại sau nhé.';
          try { const data = await res.json(); message = data.error || message; resetAfter = Boolean(data.reset); } catch { /* keep default */ }
          acc = message; paint(); el.classList.add('error');
          return;
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        const drain = final => {
          buffer = buffer.replace(/\r\n/g, '\n');
          let cut;
          while ((cut = buffer.indexOf('\n\n')) >= 0 || (final && buffer.trim())) {
            const chunk = cut >= 0 ? buffer.slice(0, cut) : buffer;
            buffer = cut >= 0 ? buffer.slice(cut + 2) : '';
            const data = chunk.split('\n').filter(l => l.startsWith('data:')).map(l => l.slice(5).replace(/^ /, '')).join('\n');
            if (data) { try { handle(JSON.parse(data)); } catch { /* ignore a malformed event */ } }
          }
        };
        for (;;) {
          const {value, done} = await reader.read();
          if (done) { buffer += decoder.decode(); drain(true); break; }
          buffer += decoder.decode(value, {stream: true});
          drain(false);
        }
        if (!acc && !el.querySelector('.chat-action, .chat-map')) { acc = 'Trợ lý chưa trả lời được, bạn thử lại nhé.'; paint(); el.classList.add('error'); }
      } catch {
        acc += (acc ? '\n\n' : '') + 'Mất kết nối, bạn thử lại nhé.'; paint(); el.classList.add('error');
      } finally {
        clearInterval(timer);
        statusLine.remove(); hint.remove();
        setBusy(false);
        scroll();
        if (resetAfter) await reset('Cuộc trò chuyện trước đã khá dài, mình bắt đầu cuộc mới nhé.');
        if (!coarse.matches) input.focus();  // don't pop the phone keyboard over the answer
      }
    }

    function autosize() {  // an empty field keeps one line: Chromium's scrollHeight would count a wrapped placeholder
      input.style.height = '';
      if (input.value) input.style.height = Math.min(input.scrollHeight, 140) + 'px';
    }
    form.addEventListener('submit', event => { event.preventDefault(); ask(input.value); });
    input.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); ask(input.value); } });
    input.addEventListener('input', () => { autosize(); syncSend(); });
    chips.addEventListener('click', async event => {
      const b = event.target.closest('[data-prompt]');
      if (!b || busy) return;
      if ('needsLocation' in b.dataset && !gps && !savedLocation()) await askLocation();
      ask(b.dataset.prompt);
    });
    newButton.addEventListener('click', () => { if (!busy) reset().then(() => { if (!coarse.matches) input.focus(); }); });

    if (root.classList.contains('chat-inline')) { load(); watchHealth(true); return; }
    const launcher = document.querySelector('[data-chat-open]');
    const remember = open => { try { sessionStorage.setItem('chat-open', open ? '1' : ''); } catch { /* storage may be blocked */ } };

    // phones: the sheet covers the page, so it is modal there: the page behind is inert and Tab stays in the sheet
    let inerted = [];
    function setModal(on) {
      inerted.forEach(el => { el.inert = false; });
      inerted = [];
      root.setAttribute('aria-modal', on ? 'true' : 'false');
      if (!on) return;
      for (let node = root; node && node !== document.body; node = node.parentElement) {
        [...node.parentElement.children].forEach(el => {
          if (el !== node && !el.inert && !['SCRIPT', 'STYLE', 'LINK'].includes(el.tagName)) { el.inert = true; inerted.push(el); }
        });
      }
    }
    const syncModal = () => setModal(!root.hidden && sheet.matches);
    sheet.addEventListener?.('change', syncModal);

    const open = () => {
      root.hidden = false; if (launcher) launcher.hidden = true;
      syncModal();
      load(); remember(true); watchHealth(true); scroll(true);
      setTimeout(() => { if (!coarse.matches) input.focus(); else root.querySelector('[data-chat-close]')?.focus(); }, 50);
    };
    const close = () => {
      root.hidden = true; setModal(false); watchHealth(false);
      if (launcher) { launcher.hidden = false; launcher.focus(); }
      remember(false);
    };
    launcher?.addEventListener('click', open);
    root.querySelector('[data-chat-close]')?.addEventListener('click', close);
    // Following a link from an answer (dish, cart, map…): on a phone the next page must not open under the sheet.
    root.addEventListener('click', event => {
      const link = event.target.closest('a[href]');
      if (link && sheet.matches && !event.defaultPrevented && !link.target) remember(false);
    });
    document.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || root.hidden || document.querySelector('.modal.show, .swal2-container')) return;
      const active = document.activeElement;
      // focus may have dropped to <body> (clicked the log, a disabled Send button…); a field elsewhere keeps its Escape
      if (!active || active === document.body || root.contains(active) || sheet.matches) close();
    });
    try { if (sessionStorage.getItem('chat-open') === '1') open(); } catch { /* ignore */ }
  });
})();
