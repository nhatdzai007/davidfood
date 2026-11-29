// Customer side of live delivery tracking (order page): a small map with the restaurant, the delivery address and the
// shipper's moving marker, plus stage / distance / ETA text, refreshed every few seconds from the order status API.
// Without a tracking panel (no shipper yet) it only watches for a shipper taking the order, then reloads to show the panel.
(() => {
  const root = document.querySelector('[data-order-status]');
  if (!root) return;
  const url = root.dataset.orderStatus;
  const panel = document.querySelector('[data-track]');
  let status = root.dataset.currentStatus;
  const WAITING = ['ready_for_pickup'], FAST = 5000, SLOW = 10000;

  async function fetchStatus() {
    const res = await fetch(url, {headers: {'Accept': 'application/json'}, credentials: 'same-origin'});
    return res.ok ? res.json() : null;
  }

  if (!panel) {
    if (!WAITING.includes(status)) return;   // other steps: the page's normal 12 s status check is enough
    setInterval(async () => {
      if (document.hidden) return;
      try { const data = await fetchStatus(); if (data && (data.tracking || data.status !== status)) location.reload(); } catch (e) { /* offline */ }
    }, SLOW);
    return;
  }

  const el = name => panel.querySelector(`[data-track-${name}]`);
  let info = null;
  try { info = JSON.parse(document.getElementById('trackData').textContent); } catch (e) { info = null; }
  let map = null, shipperMarker = null, route = null, accuracyCircle = null, fitted = false, animation = null;

  const km = value => (value < 1 ? `${Math.round(value * 1000)} m` : `${value.toFixed(1).replace('.', ',')} km`);
  const ago = seconds => (seconds < 10 ? 'vừa xong' : seconds < 60 ? `${seconds} giây trước` : `${Math.round(seconds / 60)} phút trước`);
  const pin = (emoji, cls) => L.divIcon({className: `track-pin ${cls}`, html: `<span>${emoji}</span>`, iconSize: [38, 38], iconAnchor: [19, 19]});

  function loadLeaflet() {
    if (window.L) return Promise.resolve();
    return new Promise((resolve, reject) => {
      const css = document.createElement('link');
      css.rel = 'stylesheet'; css.href = panel.dataset.leafletCss;
      document.head.appendChild(css);
      const js = document.createElement('script');
      js.src = panel.dataset.leafletJs; js.onload = resolve; js.onerror = reject;
      document.head.appendChild(js);
    });
  }

  function initMap(data) {
    map = L.map('trackMap', {zoomControl: true, attributionControl: true, scrollWheelZoom: false});
    if (window.addBaseTiles) addBaseTiles(map);
    else L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'}).addTo(map);
    L.marker([data.restaurant.lat, data.restaurant.lng], {icon: pin('🏪', 'shop'), title: data.restaurant.name}).addTo(map).bindTooltip(data.restaurant.name);
    L.marker([data.destination.lat, data.destination.lng], {icon: pin('🏠', 'home'), title: 'Nơi nhận hàng'}).addTo(map).bindTooltip('Nơi nhận hàng');
    map.fitBounds([[data.restaurant.lat, data.restaurant.lng], [data.destination.lat, data.destination.lng]], {padding: [36, 36], maxZoom: 16});
  }

  // Glide the marker to the new fix instead of jumping.
  function moveMarker(lat, lng) {
    const from = shipperMarker.getLatLng(), start = performance.now(), duration = 1200;
    if (animation) cancelAnimationFrame(animation);
    const step = now => {
      const t = Math.min(1, (now - start) / duration), ease = t * (2 - t);
      shipperMarker.setLatLng([from.lat + (lat - from.lat) * ease, from.lng + (lng - from.lng) * ease]);
      if (t < 1) animation = requestAnimationFrame(step);
    };
    animation = requestAnimationFrame(step);
  }

  function render(data) {
    info = data;
    el('stage').textContent = data.stage;
    const position = data.position, eta = el('eta'), updated = el('updated');
    panel.dataset.state = !position ? 'waiting' : position.stale ? 'stale' : 'live';
    if (!position) {
      eta.hidden = true;
      updated.textContent = 'Shipper chưa chia sẻ vị trí. Bạn vẫn nhận thông báo khi đơn đổi trạng thái.';
      return;
    }
    panel.dataset.lat = position.lat; panel.dataset.lng = position.lng;   // also read by the browser tests
    eta.hidden = false;
    eta.textContent = `Còn khoảng ${km(data.remaining_km)} · dự kiến ~${data.eta_minutes} phút` + (data.to_restaurant ? ' (gồm lấy món)' : '');
    updated.textContent = position.stale
      ? `Mất tín hiệu vị trí từ ${ago(position.age)}. Đây là vị trí cuối cùng của shipper.`
      : `Vị trí cập nhật ${ago(position.age)}` + (position.accuracy ? ` · sai số ±${position.accuracy} m` : '') + ' · khoảng cách theo đường chim bay';
    if (!map) return;
    const target = data.to_restaurant ? data.restaurant : data.destination;
    if (!shipperMarker) {
      shipperMarker = L.marker([position.lat, position.lng], {icon: pin('🛵', 'rider'), zIndexOffset: 500, title: data.shipper.name}).addTo(map);
      route = L.polyline([[position.lat, position.lng], [target.lat, target.lng]], {color: '#ff6b35', weight: 3, dashArray: '6 8', opacity: .85}).addTo(map);
    } else {
      moveMarker(position.lat, position.lng);
      route.setLatLngs([[position.lat, position.lng], [target.lat, target.lng]]);
    }
    shipperMarker.setOpacity(position.stale ? .55 : 1);
    if (position.accuracy && position.accuracy > 30) {
      if (!accuracyCircle) accuracyCircle = L.circle([position.lat, position.lng], {radius: position.accuracy, color: '#ff6b35', weight: 1, fillOpacity: .08}).addTo(map);
      else accuracyCircle.setLatLng([position.lat, position.lng]).setRadius(position.accuracy);
    } else if (accuracyCircle) { map.removeLayer(accuracyCircle); accuracyCircle = null; }
    if (!fitted) {
      fitted = true;
      map.fitBounds([[position.lat, position.lng], [data.restaurant.lat, data.restaurant.lng], [data.destination.lat, data.destination.lng]], {padding: [36, 36], maxZoom: 16});
    } else if (!map.getBounds().pad(-0.1).contains([position.lat, position.lng])) {
      map.panTo([position.lat, position.lng]);
    }
  }

  async function poll() {
    if (document.hidden) return;
    try {
      const data = await fetchStatus();
      if (!data) return;
      if (data.status !== status || !data.tracking) { location.reload(); return; }   // next step, or the delivery ended
      render(data.tracking);
    } catch (e) { /* keep the last position while offline */ }
  }

  if (info) render(info);   // text first; the map follows when Leaflet has loaded
  loadLeaflet().then(() => { if (info) { initMap(info); render(info); } }).catch(() => {
    document.getElementById('trackMap').textContent = 'Không tải được bản đồ. Thông tin khoảng cách vẫn cập nhật ở trên.';
  });
  setInterval(poll, FAST);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
})();
