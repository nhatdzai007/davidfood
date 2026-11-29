(() => {
  const root = document.querySelector('[data-nearby]');
  if (!root || !window.L) return;
  const $ = sel => root.querySelector(sel);
  const $$ = sel => [...root.querySelectorAll(sel)];
  const KIND = {
    restaurant: {emoji: '🍽️', color: '#ff6b35'}, fast_food: {emoji: '🍔', color: '#e0a100'}, cafe: {emoji: '☕', color: '#8a5a3c'},
    food_court: {emoji: '🥘', color: '#8051c9'}, ice_cream: {emoji: '🍦', color: '#e2508f'},
  };
  const kindOf = k => KIND[k] || KIND.restaurant;
  const REFETCH_METERS = 250;
  const DEFAULT = {lat: Number(root.dataset.lat), lng: Number(root.dataset.lng)};
  const SAVED = root.dataset.savedLat ? {lat: Number(root.dataset.savedLat), lng: Number(root.dataset.savedLng)} : null;
  const mobile = window.matchMedia('(max-width: 800px)');

  const gate = $('[data-gate]'), app = $('[data-app]'), gateStatus = $('[data-gate-status]');
  const status = $('[data-status]'), whereText = $('[data-where-text]'), where = $('[data-where]'), panel = $('[data-panel]');
  let map, placeLayer, meMarker, accuracyCircle, radiusCircle;
  let position = null, mode = null, watchId = null, lastFetch = null, controller = null, gpsInFlight = false;
  let radius = 2000, kind = '', places = [], suggestions = [], foodie = [], activeId = null;
  const markers = {};

  // ---------------------------------------------------------------- helpers
  function el(tag, props = {}, children = []) {
    const node = Object.assign(document.createElement(tag), props);
    [].concat(children).forEach(child => child != null && child !== false && node.append(child));
    return node;
  }
  const icons = () => { if (window.lucide) lucide.createIcons(); };
  const fmtDistance = km => km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1).replace(/\.0$/, '').replace('.', ',')} km`;
  const round3 = x => Math.round(x * 1000) / 1000;  // ~100 m: all the server needs to find nearby places
  function meters(a, b) {
    const rad = x => x * Math.PI / 180, dLat = rad(b.lat - a.lat), dLng = rad(b.lng - a.lng);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
    return 12742000 * Math.asin(Math.sqrt(Math.min(1, h)));
  }
  // Only the destination: Google Maps uses the phone's own location as the start, so ours never leaves the page.
  const directions = p => `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;
  const shareWithSite = (lat, lng, accuracy) => DavidGeo.remember(lat, lng, accuracy);  // header, chat and server lists use it
  $$('[data-emoji]').forEach(span => { span.textContent = kindOf(span.dataset.emoji).emoji + ' '; });

  // ---------------------------------------------------------------- step 1: permission gate
  function showGateHelp(which, reason) {
    const help = which && $(`[data-${which}]`);
    $('[data-denied]').hidden = which !== 'denied';
    $('[data-insecure]').hidden = which !== 'insecure';
    $('[data-unavailable]').hidden = which !== 'unavailable';
    if (which === 'insecure') $('[data-insecure-text]').textContent = DavidGeo.explain('insecure');
    if (which === 'unavailable') $('[data-unavailable-text]').textContent = DavidGeo.explain(reason);
    $('[data-allow]').hidden = Boolean(which);          // the other choices (saved address, pick on map) stay available
    gate.classList.toggle('has-help', Boolean(which));
    if (help) help.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  }

  async function requestGPS({silent = false} = {}) {
    if (gpsInFlight) return;
    gpsInFlight = true;
    const allow = $('[data-allow]');
    if (!silent) gateStatus.textContent = 'Trình duyệt đang hỏi quyền vị trí – bạn bấm “Cho phép” nhé…';
    allow.disabled = true;
    $$('[data-retry]').forEach(b => { b.disabled = true; });
    try {
      const fix = await DavidGeo.locate({onRetry: () => { gateStatus.textContent = DavidGeo.RETRY_TEXT; }});
      gateStatus.textContent = '';
      showGateHelp(null);
      openApp();
      onFix(fix);
      watchGPS(fix.highAccuracy);
    } catch (error) {
      gateStatus.textContent = '';
      const reason = error?.reason || 'timeout';
      showGateHelp(reason === 'denied' || reason === 'insecure' ? reason : 'unavailable', reason);
    } finally {
      gpsInFlight = false;
      allow.disabled = false;
      $$('[data-retry]').forEach(b => { b.disabled = false; });
    }
  }

  // Keep the accuracy that worked: a PC that only got a Wi-Fi fix would time out forever waiting for GPS.
  function watchGPS(highAccuracy = true) {
    if (watchId !== null || !navigator.geolocation) return;
    watchId = navigator.geolocation.watchPosition(onGPS, error => { if (error.code === 1) permissionRevoked(); },
      {enableHighAccuracy: highAccuracy, maximumAge: 10000, timeout: highAccuracy ? 20000 : 60000});
  }
  function stopWatch() { if (watchId !== null) { navigator.geolocation.clearWatch(watchId); watchId = null; } }
  function onFix(fix) {
    shareWithSite(fix.lat, fix.lng, fix.accuracy);
    setPosition(fix.lat, fix.lng, fix.accuracy, 'gps');
  }
  const onGPS = pos => onFix({lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy});
  function permissionRevoked() {
    stopWatch();
    if (!map) { showGateHelp('denied'); return; }
    if (mode === 'gps') { mode = 'manual'; showMode(0); }
    accuracyCircle?.setRadius(0);
    setStatus('Bạn đã tắt quyền vị trí. Bấm vào bản đồ để chọn vị trí khác.');
  }

  root.addEventListener('click', event => {
    const target = event.target.closest('[data-allow],[data-retry],[data-manual],[data-use-saved]');
    if (!target) return;
    if (target.matches('[data-allow],[data-retry]')) requestGPS();
    else if (target.matches('[data-use-saved]')) { openApp(); setPosition(SAVED.lat, SAVED.lng, 0, 'saved'); }
    // Manual pick: no assumed position any more — show the city (or around the saved address) and wait for a tap.
    else {
      openApp();
      map.setView([DEFAULT.lat, DEFAULT.lng], SAVED ? 15 : 13);
      $('[data-pick-hint]').hidden = false;
      whereText.textContent = 'Bấm vào bản đồ để chọn vị trí của bạn';
      setStatus('Chạm vào bản đồ ở nơi bạn đang đứng để tìm quán quanh đó.');
    }
  });

  // ---------------------------------------------------------------- step 2: the map
  function fitHeight() {  // the map fills the window below the header, whatever its height on this device
    root.style.setProperty('--nb-top', `${Math.max(0, app.getBoundingClientRect().top + window.scrollY)}px`);
  }
  function openApp() {
    gate.hidden = true;
    app.hidden = false;
    fitHeight();
    if (!map) initMap();
    setTimeout(() => map.invalidateSize(), 60);
    icons();
  }

  function initMap() {
    map = L.map('nearbyMap', {zoomControl: false}).setView([DEFAULT.lat, DEFAULT.lng], 15);
    L.control.zoom({position: 'topright'}).addTo(map);
    window.addBaseTiles(map);
    // Many restaurants sit on the same streets: group close pins into numbered clusters (Leaflet.markercluster, vendored).
    placeLayer = (L.markerClusterGroup ? L.markerClusterGroup({showCoverageOnHover: false, maxClusterRadius: 45, spiderfyOnMaxZoom: true}) : L.layerGroup()).addTo(map);
    map.on('click', event => {
      stopWatch();
      $('[data-pick-hint]').hidden = true;
      setPosition(event.latlng.lat, event.latlng.lng, 0, 'manual');
    });
    window.addEventListener('resize', () => { fitHeight(); map.invalidateSize(); });
  }

  // Space the panel (desktop, left) or bottom sheet (mobile) covers, so pins are never centred underneath it.
  function covered() {
    if (!panel.offsetParent) return {left: 0, bottom: 0};
    if (!mobile.matches) return {left: panel.offsetWidth + 16, bottom: 0};
    // the sheet may be mid-animation, so use its resting height (matches .nb-panel in style.css)
    return {left: 0, bottom: app.clientHeight * (panel.classList.contains('is-open') ? .9 : .54)};
  }
  function fitRadius() {
    const c = covered();
    map.fitBounds(radiusCircle.getBounds(), {paddingTopLeft: [c.left + 20, 80], paddingBottomRight: [20, c.bottom + 20], maxZoom: 17});
  }
  function flyVisible(latlng, zoom) {  // put `latlng` in the part of the map not under the panel, low enough for its popup
    const c = covered(), size = map.getSize();
    const want = L.point(c.left + (size.x - c.left) / 2, Math.max(size.y * .5, (size.y - c.bottom) * .72));
    const point = map.project(latlng, zoom).subtract(want.subtract(size.divideBy(2)));
    map.flyTo(map.unproject(point, zoom), zoom, {duration: .6});
  }
  function openPopup(id) {  // keep the popup clear of the top bar and of the panel / bottom sheet
    const marker = markers[id];
    if (!marker) return;
    const c = covered();
    Object.assign(marker.getPopup().options, {autoPanPaddingTopLeft: L.point(c.left + 10, 70), autoPanPaddingBottomRight: L.point(10, c.bottom + 10)});
    if (placeLayer.zoomToShowLayer) placeLayer.zoomToShowLayer(marker, () => marker.openPopup());  // pin may be inside a cluster
    else marker.openPopup();
  }

  function showMode(accuracy) {
    const labels = {gps: accuracy ? `Vị trí của bạn · ±${Math.round(accuracy)} m` : 'Vị trí của bạn', saved: 'Địa chỉ đã lưu',
                    manual: 'Vị trí bạn chọn'};
    whereText.textContent = labels[mode] || 'Vị trí';
    where.classList.toggle('is-gps', mode === 'gps');
  }

  function setPosition(lat, lng, accuracy, newMode) {
    position = {lat, lng};
    const first = !meMarker, radiusChanged = radiusCircle && radiusCircle.getRadius() !== radius;
    mode = newMode;
    if (first) {
      meMarker = L.marker([lat, lng], {icon: L.divIcon({className: '', html: '<span class="nb-me"><i></i></span>', iconSize: [22, 22], iconAnchor: [11, 11]}),
        zIndexOffset: 1000, keyboard: false}).addTo(map).bindTooltip('Bạn đang ở đây');
      accuracyCircle = L.circle([lat, lng], {radius: accuracy || 0, color: '#1a73e8', weight: 1, fillOpacity: .08, interactive: false}).addTo(map);
      radiusCircle = L.circle([lat, lng], {radius, color: '#ff6b35', weight: 1.5, dashArray: '6 8', fill: false, interactive: false}).addTo(map);
    } else {
      meMarker.setLatLng([lat, lng]); accuracyCircle.setLatLng([lat, lng]).setRadius(accuracy || 0); radiusCircle.setLatLng([lat, lng]).setRadius(radius);
    }
    showMode(accuracy);
    if (first || radiusChanged || mode !== 'gps') fitRadius();  // GPS updates while walking don't yank the map around
    if (!lastFetch || lastFetch.radius !== radius || meters(lastFetch, position) > REFETCH_METERS) load();
    else refreshDistances();
  }

  function setStatus(text) { status.textContent = text; }

  // ---------------------------------------------------------------- data
  function refreshDistances() {  // the server only saw a rounded position, so distances are measured here
    if (!position) return;
    places.forEach(p => { p.distance = meters(position, p) / 1000; });
    places.sort((a, b) => a.distance - b.distance);
    const byId = Object.fromEntries(places.map(p => [p.id, p]));
    suggestions.forEach(s => { if (byId[s.place_id]) s.distance = byId[s.place_id].distance; });
    renderAll();
  }

  async function load() {
    if (!position) return;
    const request = {...position, radius};
    controller?.abort();
    const mine = controller = new AbortController();
    setStatus('Đang tìm quán quanh bạn…');
    root.classList.add('is-loading');
    renderSkeleton();
    try {
      const params = new URLSearchParams({lat: round3(request.lat), lng: round3(request.lng), radius});
      const response = await fetch(`${root.dataset.api}?${params}`, {headers: {Accept: 'application/json'}, signal: mine.signal});
      if (!(response.headers.get('content-type') || '').includes('application/json')) throw new Error('not json');
      const data = await response.json();
      if (!response.ok) { fail(data.error || 'Không tải được dữ liệu.'); return; }
      lastFetch = request;
      places = data.places || []; suggestions = data.suggestions || []; foodie = data.foodie || [];
      refreshDistances();
      if (data.error && !places.length) { fail(data.error); renderOrder(); return; }
      const snapshot = places[0]?.from_snapshot, stale = places[0]?.stale;
      setStatus(data.error ? data.error : places.length
        ? `${places.length} quán thực tế trong bán kính ${fmtDistance(radius / 1000)}${snapshot ? ' · dữ liệu lưu sẵn' : stale ? ' · dữ liệu đã lưu tạm' : ''}${mode === 'gps' ? ' · tự cập nhật khi bạn di chuyển' : ''}`
        : 'Chưa có quán nào trên OpenStreetMap ở đây – thử tăng bán kính.');
    } catch (error) {
      if (error.name !== 'AbortError') fail('Mất kết nối. Kiểm tra mạng rồi thử lại.');
    } finally {
      if (controller === mine) root.classList.remove('is-loading');  // a newer request is still running otherwise
    }
  }

  function fail(reason) {
    setStatus(reason);
    places = []; suggestions = []; foodie = [];
    renderEmpty(reason); renderDishes(); renderOrder();
  }

  // ---------------------------------------------------------------- rendering
  function renderSkeleton() {
    $('[data-list="places"]').replaceChildren(...Array.from({length: 4}, () => el('li', {className: 'nb-skeleton'}, [el('span'), el('div', {}, [el('i'), el('i')])])));
  }
  function renderEmpty(reason) {
    const retry = el('button', {type: 'button', className: 'btn btn-white btn-sm', textContent: 'Thử lại'});
    retry.addEventListener('click', load);
    $('[data-list="places"]').replaceChildren(el('li', {className: 'nb-empty'}, [el('b', {textContent: '🍽️ Chưa tải được quán'}), el('small', {textContent: reason || 'Hãy thử lại sau ít phút.'}), retry]));
    $('[data-count]').textContent = '';
    $('[data-tab-count="places"]').textContent = '';
    placeLayer.clearLayers();
  }

  const metaOf = p => [...new Set([p.kind_label, p.cuisine_label].filter(Boolean))].join(' · ');  // no "Cà phê · Cà phê"

  function popup(p) {
    const meta = metaOf(p);
    return el('div', {className: 'nb-pop'}, [
      el('strong', {textContent: p.name}),
      meta && el('small', {textContent: meta}),
      p.address && el('p', {textContent: p.address}),
      p.opening_hours && el('p', {textContent: `🕒 ${p.opening_hours}`}),
      el('p', {className: 'nb-pop-dist', textContent: `📍 Cách bạn ${fmtDistance(p.distance)}`}),
      el('div', {className: 'nb-pop-actions'}, [
        el('a', {href: directions(p), target: '_blank', rel: 'noopener noreferrer', className: 'btn btn-primary btn-sm', textContent: 'Chỉ đường'}),
        p.osm_url && el('a', {href: p.osm_url, target: '_blank', rel: 'noopener noreferrer', className: 'btn btn-white btn-sm', textContent: 'Thông tin quán'})]),
    ]);
  }

  function pinIcon(p, active) {
    const k = kindOf(p.kind);
    return L.divIcon({className: '', iconSize: [36, 44], iconAnchor: [18, 42], popupAnchor: [0, -38],
      html: `<span class="nb-pin${active ? ' is-active' : ''}" style="--c:${k.color}"><b>${k.emoji}</b></span>`});
  }

  function setSheet(open) {
    panel.classList.toggle('is-open', open);
    $('[data-handle]').setAttribute('aria-expanded', open);
  }

  function focus(id, {fly = true} = {}) {
    const p = places.find(x => x.id === id);
    if (!p) return;
    if (activeId && markers[activeId]) markers[activeId].setIcon(pinIcon(places.find(x => x.id === activeId) || p, false));
    activeId = id;
    markers[id]?.setIcon(pinIcon(p, true));
    if (mobile.matches) setSheet(false);  // on a phone, make room so the chosen pin is visible above the sheet
    if (fly) { map.once('moveend', () => openPopup(id)); flyVisible([p.lat, p.lng], Math.max(map.getZoom(), 17)); }
    else openPopup(id);
    $$('.nb-card').forEach(card => card.classList.toggle('is-active', card.dataset.id === id));
    $(`.nb-card[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  }

  function renderPlaces() {
    placeLayer.clearLayers();
    Object.keys(markers).forEach(key => delete markers[key]);
    const visible = places.filter(p => !kind || p.kind === kind);
    visible.forEach(p => {
      markers[p.id] = L.marker([p.lat, p.lng], {icon: pinIcon(p, p.id === activeId), title: p.name, riseOnHover: true})
        .bindPopup(() => popup(p), {className: 'nb-popup', maxWidth: 260})
        .on('click', () => focus(p.id, {fly: false}))
        .addTo(placeLayer);
    });
    $('[data-count]').textContent = visible.length ? `${visible.length} quán` : '';
    $('[data-tab-count="places"]').textContent = visible.length || '';
    const list = $('[data-list="places"]');
    if (!visible.length) {
      list.replaceChildren(el('li', {className: 'nb-empty'}, [el('b', {textContent: 'Không có quán phù hợp'}), el('small', {textContent: 'Thử bỏ bộ lọc hoặc tăng bán kính.'})]));
      return;
    }
    list.replaceChildren(...visible.map(p => {
      const k = kindOf(p.kind);
      const card = el('button', {type: 'button', className: `nb-card${p.id === activeId ? ' is-active' : ''}`}, [
        el('span', {className: 'nb-card-emoji', style: `--c:${k.color}`, textContent: k.emoji}),
        el('span', {className: 'nb-card-body'}, [
          el('b', {textContent: p.name}),
          el('small', {textContent: metaOf(p)}),
          p.address && el('small', {className: 'nb-card-addr', textContent: p.address})]),
        el('span', {className: 'nb-dist', textContent: fmtDistance(p.distance)})]);
      card.dataset.id = p.id;
      card.addEventListener('click', () => focus(p.id));
      const go = el('a', {className: 'nb-go', href: directions(p), target: '_blank', rel: 'noopener noreferrer', title: `Chỉ đường tới ${p.name}`, ariaLabel: `Chỉ đường tới ${p.name}`, textContent: '➜'});
      return el('li', {}, [card, go]);
    }));
  }

  function renderDishes() {
    $('[data-tab-count="dishes"]').textContent = suggestions.length || '';
    const box = $('[data-list="dishes"]');
    if (!suggestions.length) { box.replaceChildren(el('p', {className: 'nb-empty', textContent: 'Chưa đủ dữ liệu để gợi ý món.'})); return; }
    box.replaceChildren(...suggestions.map(s => {
      const b = el('button', {type: 'button', className: 'nb-dish'}, [el('b', {textContent: s.name}), el('small', {textContent: `${s.cuisine} · có ở ${s.place} (${fmtDistance(s.distance)})`})]);
      b.addEventListener('click', () => { kind = ''; syncChips(); renderPlaces(); switchTab('places'); focus(s.place_id); });
      return b;
    }));
  }

  function renderOrder() {
    $('[data-tab-count="order"]').textContent = foodie.length || '';
    const box = $('[data-list="order"]');
    if (!foodie.length) { box.replaceChildren(el('p', {className: 'nb-empty', textContent: 'Chưa có nhà hàng đối tác giao tới vị trí này.'})); return; }
    box.replaceChildren(...foodie.map(d => el('a', {className: 'nb-order', href: d.url}, [
      el('img', {src: d.image, alt: d.name, loading: 'lazy'}),
      el('span', {}, [el('b', {textContent: d.name}), el('small', {textContent: `${d.restaurant} · ${fmtDistance(d.distance)}`}),
                      el('em', {textContent: `${d.price.toLocaleString('vi-VN')}đ`})])])));
  }
  function renderAll() { renderPlaces(); renderDishes(); renderOrder(); }

  // ---------------------------------------------------------------- controls
  function switchTab(name) {
    $$('[data-tab]').forEach(tab => { const on = tab.dataset.tab === name; tab.classList.toggle('active', on); tab.setAttribute('aria-selected', on); });
    $$('[data-list]').forEach(list => { list.hidden = list.dataset.list !== name; });
  }
  function syncChips() { $$('[data-kind]').forEach(b => b.classList.toggle('active', b.dataset.kind === kind)); }

  $$('[data-tab]').forEach(tab => tab.addEventListener('click', () => { switchTab(tab.dataset.tab); if (mobile.matches) setSheet(true); }));
  $$('[data-kind]').forEach(b => b.addEventListener('click', () => { kind = b.dataset.kind; syncChips(); renderPlaces(); }));
  $$('[data-r]').forEach(b => b.addEventListener('click', () => {
    radius = Number(b.dataset.r);
    $$('[data-r]').forEach(x => { const on = x === b; x.classList.toggle('active', on); x.setAttribute('aria-checked', on); });
    if (position) setPosition(position.lat, position.lng, accuracyCircle?.getRadius(), mode);
  }));
  const toggleSheet = () => setSheet(!panel.classList.contains('is-open'));
  $('[data-handle]').addEventListener('click', toggleSheet);
  $('.nb-panel-head').addEventListener('click', () => { if (mobile.matches) toggleSheet(); });
  // Phones: drag the handle or the title up to see more places, down to see more map.
  let dragY = null;
  [$('[data-handle]'), $('.nb-panel-head')].forEach(el => {
    el.addEventListener('touchstart', event => { dragY = event.touches[0].clientY; }, {passive: true});
    el.addEventListener('touchend', event => {
      if (dragY === null || !mobile.matches) return;
      const dy = event.changedTouches[0].clientY - dragY;
      dragY = null;
      if (Math.abs(dy) < 30) return;          // a tap: the click handler toggles
      event.preventDefault();                   // a swipe: no extra click toggle
      setSheet(dy < 0);
    });
  });
  $('[data-locate]').addEventListener('click', () => {
    if (mode === 'gps' && watchId !== null && position) { flyVisible([position.lat, position.lng], 16); return; }
    setStatus('Đang lấy vị trí của bạn…');
    DavidGeo.locate({onRetry: () => setStatus(DavidGeo.RETRY_TEXT)}).then(
      fix => { $('[data-pick-hint]').hidden = true; onFix(fix); watchGPS(fix.highAccuracy); },
      error => setStatus(DavidGeo.explain(error?.reason)));
  });

  // ---------------------------------------------------------------- start
  (async () => {
    if (!window.isSecureContext) { showGateHelp('insecure'); icons(); return; }
    if (!navigator.geolocation) { showGateHelp('unavailable', 'unsupported'); icons(); return; }
    const known = DavidGeo.current();
    if (known) {  // located earlier in this visit: open the map there at once, then keep following the device
      openApp();
      setPosition(known.lat, known.lng, known.accuracy, 'gps');
      watchGPS(!(known.accuracy > 100));
      icons();
      return;
    }
    try {
      const permission = await navigator.permissions?.query({name: 'geolocation'});
      // Use the current position straight away: no click needed (the browser asks once if it has not been allowed yet).
      if (permission?.state === 'denied') showGateHelp('denied');
      else requestGPS({silent: permission?.state === 'granted'});
      permission?.addEventListener?.('change', () => {
        if (permission.state === 'granted' && !map) requestGPS({silent: true});
        else if (permission.state === 'denied') permissionRevoked();
      });
    } catch { requestGPS(); /* Permissions API unavailable (older Safari): just ask */ }
    icons();
  })();
})();
