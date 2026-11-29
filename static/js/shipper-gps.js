// Shipper side of live delivery tracking: while the shipper holds an active delivery, this page watches the device GPS
// and posts the position every few seconds, so the customer's order page can show where the food is.
// It only runs when the server rendered the chip (= at least one active delivery); nothing is sent while idle.
(() => {
  const chip = document.querySelector('[data-shipper-gps]');
  if (!chip) return;
  const text = chip.querySelector('[data-gps-text]');
  const retry = chip.querySelector('[data-gps-retry]');
  const MIN_INTERVAL = 4000;    // at most one upload every 4 s while moving
  const HEARTBEAT = 20000;      // standing still: resend so the customer does not see "signal lost"
  const MIN_MOVE_M = 12;
  let watchId = null, last = null, lastSent = 0, stopped = false, heartbeat = null;

  const show = (state, message, canRetry = false) => {
    chip.dataset.state = state;
    text.textContent = message;
    retry.hidden = !canRetry;
  };
  const metres = (a, b) => {
    const rad = x => x * Math.PI / 180, R = 6371000;
    const dLat = rad(b.lat - a.lat), dLng = rad(b.lng - a.lng);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(Math.min(1, h)));
  };

  async function send(fix) {
    lastSent = Date.now();
    const body = new URLSearchParams({lat: fix.lat, lng: fix.lng, accuracy: Math.round(fix.accuracy || 0)});
    try {
      const res = await fetch(chip.dataset.url, {method: 'POST', body, credentials: 'same-origin',
        headers: {'X-CSRFToken': chip.dataset.csrf, 'Accept': 'application/json'}});
      if (!res.ok) { show('error', 'Chưa gửi được vị trí, sẽ thử lại…'); return; }
      const out = await res.json();
      if (!out.tracking) { stop(); chip.hidden = true; return; }   // no active delivery any more
      show('ok', `Đang chia sẻ vị trí với khách · sai số ±${Math.round(fix.accuracy || 0)} m`);
      chip.dataset.sent = String(Number(chip.dataset.sent || 0) + 1);
    } catch (e) {
      show('error', 'Mất mạng, sẽ gửi lại vị trí khi có kết nối…');
    }
  }

  function onFix(position) {
    const fix = {lat: position.coords.latitude, lng: position.coords.longitude, accuracy: position.coords.accuracy};
    const moved = last ? metres(last, fix) : Infinity;
    last = fix;
    if (Date.now() - lastSent >= MIN_INTERVAL && (moved >= MIN_MOVE_M || Date.now() - lastSent >= HEARTBEAT)) send(fix);
  }
  function onError(error) {
    if (error && error.code === 1) {
      stop();
      show('denied', 'Bạn chưa cho phép vị trí nên khách không theo dõi được đơn. Hãy bật quyền Vị trí cho trang này.', true);
    } else if (!last) {
      show('error', 'Chưa lấy được vị trí. Hãy bật GPS và ra chỗ thoáng.', true);
    }
  }
  function stop() {
    stopped = true;
    if (watchId !== null) navigator.geolocation.clearWatch(watchId);
    if (heartbeat) clearInterval(heartbeat);
    watchId = heartbeat = null;
  }
  function start() {
    if (!('geolocation' in navigator)) { show('error', 'Thiết bị này không hỗ trợ định vị.'); return; }
    if (!window.isSecureContext) { show('error', 'Định vị chỉ hoạt động trên HTTPS hoặc localhost.'); return; }
    stopped = false;
    show('waiting', 'Đang lấy vị trí để khách theo dõi đơn…');
    watchId = navigator.geolocation.watchPosition(onFix, onError, {enableHighAccuracy: true, maximumAge: 5000, timeout: 20000});
    heartbeat = setInterval(() => { if (!stopped && last && Date.now() - lastSent >= HEARTBEAT) send(last); }, 5000);
  }

  retry.addEventListener('click', start);
  // Coming back to the tab: send the latest fix straight away.
  document.addEventListener('visibilitychange', () => { if (!document.hidden && !stopped && last) send(last); });
  // Keep the phone screen on while delivering, where the browser allows it (tracking stops when the tab is suspended).
  if ('wakeLock' in navigator) {
    const lock = () => navigator.wakeLock.request('screen').catch(() => { /* not allowed: nothing to do */ });
    lock();
    document.addEventListener('visibilitychange', () => { if (!document.hidden) lock(); });
  }
  start();
})();
