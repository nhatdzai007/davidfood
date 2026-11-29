// Shared browser geolocation for the whole site (header, map, chat, recommendation form).
// Every visit starts from the visitor's CURRENT position: there is no fixed default location any more.
// A PC without GPS locates through Windows/Wi-Fi, and the first fix often takes longer than a phone's GPS:
// try high accuracy briefly, then fall back to a network fix with a long timeout instead of giving up.
(() => {
  const FIRST = {enableHighAccuracy: true, timeout: 12000, maximumAge: 60000};
  const FALLBACK = {enableHighAccuracy: false, timeout: 30000, maximumAge: Infinity};
  const KEY = 'davidfood-location', ASKED = 'davidfood-geo-asked', RELOADED = 'davidfood-geo-reloaded';
  const COOKIE = 'df_loc', LABEL_COOKIE = 'df_loc_name', FRESH_MS = 10 * 60 * 1000;
  const round3 = x => Math.round(x * 1000) / 1000;  // ~100 m: all the server needs to find nearby places
  const store = {
    get: k => { try { return sessionStorage.getItem(k); } catch { return null; } },
    set: (k, v) => { try { sessionStorage.setItem(k, v); } catch { /* blocked storage */ } },
    drop: k => { try { sessionStorage.removeItem(k); } catch { /* blocked storage */ } },
  };

  function once(options) {
    return new Promise((resolve, reject) => navigator.geolocation.getCurrentPosition(resolve, reject, options));
  }
  const reasonOf = error => (error && error.code === 1 ? 'denied' : error && error.code === 2 ? 'unavailable' : 'timeout');

  // ---- the remembered position: sessionStorage for the scripts, a session cookie (rounded) for server-rendered lists ----
  // A place the visitor picked by hand (search, map pin, saved address) stays for the whole browser session;
  // a GPS fix is refreshed after 10 minutes.
  function current() {
    try {
      const loc = JSON.parse(store.get(KEY) || 'null');
      return loc && (loc.manual || Date.now() - loc.at < FRESH_MS) ? loc : null;
    } catch { return null; }
  }
  const secure = () => (location.protocol === 'https:' ? '; Secure' : '');
  function setLabelCookie(label) {
    document.cookie = label
      ? `${LABEL_COOKIE}=${encodeURIComponent(label.slice(0, 90))}; path=/; SameSite=Lax${secure()}`
      : `${LABEL_COOKIE}=; path=/; max-age=0; SameSite=Lax`;
  }
  function remember(lat, lng, accuracy, {label = '', manual = false} = {}) {
    const loc = {lat: round3(lat), lng: round3(lng), accuracy: Math.round(accuracy || 0), at: Date.now(), label, manual};
    store.set(KEY, JSON.stringify(loc));
    document.cookie = `${COOKIE}=${loc.lat}_${loc.lng}; path=/; SameSite=Lax${secure()}`;
    setLabelCookie(label);
    showLabel('ok');
    window.dispatchEvent(new CustomEvent('davidfood:location', {detail: loc}));
    if (!label) nameCurrent(lat, lng);
    return loc;
  }
  // Street name for a GPS fix, so the header reads "Phố Phạm Văn Bạch" instead of a generic "Vị trí hiện tại".
  async function reverse(lat, lng) {
    try {
      const response = await fetch(`/api/dia-chi/vi-tri/?lat=${lat}&lng=${lng}`, {headers: {Accept: 'application/json'}});
      return response.ok ? await response.json() : null;
    } catch { return null; }
  }
  async function nameCurrent(lat, lng) {
    const place = await reverse(lat, lng);
    const loc = current();
    if (!place?.title || !loc || loc.label) return;
    loc.label = place.address ? `${place.title}, ${place.address.split(',')[0]}` : place.title;
    if (loc.label.endsWith(`, ${place.title}`)) loc.label = place.title;
    store.set(KEY, JSON.stringify(loc));
    setLabelCookie(loc.label);
    showLabel('ok');
  }
  function forget() {
    store.drop(KEY);
    document.cookie = `${COOKIE}=; path=/; max-age=0; SameSite=Lax`;
    setLabelCookie('');
    showLabel('off');
    window.dispatchEvent(new CustomEvent('davidfood:location', {detail: null}));
  }

  // Resolves {lat, lng, accuracy, highAccuracy}; rejects {reason: 'insecure'|'unsupported'|'denied'|'unavailable'|'timeout'}.
  async function locate({onRetry} = {}) {
    if (!window.isSecureContext) throw {reason: 'insecure'};
    if (!navigator.geolocation) throw {reason: 'unsupported'};
    let pos, highAccuracy = true;
    try {
      pos = await once(FIRST);
    } catch (error) {
      if (error.code === 1) throw {reason: 'denied'};
      onRetry?.();
      highAccuracy = false;
      try { pos = await once(FALLBACK); } catch (again) { throw {reason: reasonOf(again)}; }
    }
    remember(pos.coords.latitude, pos.coords.longitude, pos.coords.accuracy);
    return {lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy, highAccuracy};
  }

  async function permission() {
    try { return (await navigator.permissions.query({name: 'geolocation'})).state; } catch { return 'prompt'; }
  }

  // The position for this visit: a fresh remembered one, else ask the device. One request at a time per page,
  // and the browser prompt is shown at most once per browser session (a dismissed prompt is not re-asked on every page).
  let pending = null;
  function ensure({prompt = true, onRetry} = {}) {
    const loc = current();
    if (loc) return Promise.resolve(loc);
    if (!pending) {
      pending = (async () => {
        if (!window.isSecureContext) throw {reason: 'insecure'};
        if (!navigator.geolocation) throw {reason: 'unsupported'};
        const state = await permission();
        if (state === 'denied') throw {reason: 'denied'};
        if (state === 'prompt' && !prompt) throw {reason: 'not_asked'};
        store.set(ASKED, '1');
        showLabel('busy');
        return locate({onRetry});
      })();
      pending.catch(error => showLabel(error?.reason === 'not_asked' ? 'idle' : 'off')).finally(() => { pending = null; });
    }
    return pending;
  }

  // Plain-text guidance per failure, shown to the visitor.
  function explain(reason) {
    const host = location.hostname;
    switch (reason) {
      case 'insecure':
        return `Trang đang mở bằng http://${host} nên trình duyệt chặn vị trí (chỉ cho phép trên https hoặc localhost). `
          + 'Trên máy tính hãy mở http://localhost:8000; trên điện thoại hãy dùng link https (chạy scripts\\demo_public.cmd).';
      case 'unsupported':
        return 'Trình duyệt này không hỗ trợ lấy vị trí. Bạn thử Chrome, Edge, Cốc Cốc hoặc Safari nhé.';
      case 'denied':
        return 'Vị trí đang bị chặn cho trang này. Bấm biểu tượng ổ khóa cạnh thanh địa chỉ → Quyền → Vị trí → Cho phép, rồi thử lại.';
      default:
        return 'Thiết bị chưa xác định được vị trí. Máy tính Windows: Cài đặt → Quyền riêng tư & bảo mật → Vị trí → bật “Dịch vụ định vị”, '
          + '“Cho phép ứng dụng truy cập vị trí” và “Cho phép ứng dụng máy tính truy cập vị trí”, đồng thời bật Wi‑Fi (máy định vị bằng Wi‑Fi). '
          + 'Điện thoại: bật Vị trí/GPS. Sau đó thử lại.';
    }
  }

  // ---- header pill: "Vị trí hiện tại" / "Đang định vị…" / "Bật vị trí" ----
  const LABEL = {ok: 'Vị trí hiện tại', busy: 'Đang định vị…', off: 'Chọn địa chỉ giao hàng', idle: 'Chọn địa chỉ giao hàng'};
  // The server may already label the header with the customer's default address; keep it while nothing better is known.
  const serverLabel = document.querySelector('[data-location-label]')?.textContent.trim();
  function showLabel(state) {
    const fallback = serverLabel && serverLabel !== LABEL.idle && serverLabel !== LABEL.ok ? serverLabel : null;
    const text = state === 'ok' ? (current()?.label || LABEL.ok) : (state !== 'busy' && fallback) || LABEL[state];
    document.querySelectorAll('[data-location-label]').forEach(node => { node.textContent = text; node.title = text; });
    document.querySelectorAll('[data-location-state]').forEach(node => { node.dataset.locationState = state; });
  }

  window.DavidGeo = {locate, ensure, current, remember, forget, explain, reverse, RETRY_TEXT: 'Đang thử định vị bằng Wi‑Fi/mạng, có thể mất tới 30 giây…'};

  // A position chosen in another tab of this browser session lives in the cookie: adopt it instead of re-locating.
  function adoptCookie() {
    const raw = document.cookie.split('; ').find(c => c.startsWith(`${COOKIE}=`));
    const [lat, lng] = (raw ? raw.slice(COOKIE.length + 1) : '').split('_').map(Number);
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || (!lat && !lng)) return false;
    const named = document.cookie.split('; ').find(c => c.startsWith(`${LABEL_COOKIE}=`));
    let label = '';
    try { label = named ? decodeURIComponent(named.slice(LABEL_COOKIE.length + 1)) : ''; } catch { /* bad encoding */ }
    store.set(KEY, JSON.stringify({lat, lng, accuracy: 0, at: Date.now(), label, manual: Boolean(label)}));
    return true;
  }

  // ---- every visit: use the current position right away ----
  function boot() {
    if (current() || adoptCookie()) { showLabel('ok'); return; }
    if (document.querySelector('[data-nearby]')) return;  // the map page runs its own location flow
    // Each visit starts from where the visitor is NOW: locate on the first page of the visit (the browser asks for
    // permission at most once per session; a refusal is not asked again on every page).
    ensure({prompt: !store.get(ASKED)}).then(() => {
      // Lists rendered on the server before the position was known (nearest restaurants…): refresh once with it.
      if (document.body.dataset.hasLocation === 'no' && document.querySelector('[data-uses-location]') && !store.get(RELOADED)) {
        store.set(RELOADED, '1');
        location.reload();
      }
    }, () => { /* the header pill and the location picker explain how to enable it */ });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
