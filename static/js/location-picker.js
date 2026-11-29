// Location picker in the style of food-delivery apps:
//  * header dialog: search-as-you-type, "use my current location", saved addresses, recent places, and a map with a
//    fixed centre pin (move the map, not the pin) plus a live street name before confirming;
//  * address book ([data-address-picker]): the same map + search fills the hidden latitude/longitude fields and
//    suggests street/district, so customers never type coordinates.
// Geocoding goes through the site's own /api/dia-chi/ endpoints (cached, polite to the free OSM services).
(() => {
  const RECENT_KEY = 'davidfood-recent-places';
  const local = {
    get: k => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* blocked storage */ } },
  };
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const icon = name => { const i = document.createElement('i'); i.dataset.lucide = name; return i; };
  const paintIcons = () => window.lucide?.createIcons();
  const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  const fold = s => (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();

  // ---------------------------------------------------------------- Leaflet, loaded only when a map is opened
  let leafletPromise = null;
  function loadLeaflet(source) {
    if (window.L) return Promise.resolve(window.L);
    if (!leafletPromise) {
      leafletPromise = new Promise((resolve, reject) => {
        if (!document.querySelector('link[data-leaflet]')) {
          const css = document.createElement('link');
          css.rel = 'stylesheet'; css.href = source.leafletCss; css.dataset.leaflet = '1';
          document.head.appendChild(css);
        }
        const script = document.createElement('script');
        script.src = source.leafletJs;
        script.onload = () => resolve(window.L);
        script.onerror = () => { leafletPromise = null; reject(new Error('leaflet')); };
        document.head.appendChild(script);
      });
    }
    return leafletPromise;
  }

  // ---------------------------------------------------------------- geocoding API
  async function searchPlaces(q, near, signal) {
    const params = new URLSearchParams({q});
    if (near) { params.set('lat', near.lat); params.set('lng', near.lng); }
    const response = await fetch(`/api/dia-chi/tim/?${params}`, {signal, headers: {Accept: 'application/json'}});
    if (!response.ok) throw new Error(response.status === 429 ? 'Bạn tìm hơi nhanh, chờ một chút rồi thử lại nhé.' : 'search');
    return (await response.json()).results || [];
  }
  const reverse = (lat, lng) => window.DavidGeo?.reverse(lat, lng) ?? Promise.resolve(null);

  // ---------------------------------------------------------------- search box with suggestions + keyboard support
  function attachSearch({input, list, clear, near, onPick, onToggle}) {
    let controller = null, items = [], active = -1;
    const show = visible => { list.hidden = !visible; onToggle?.(visible); input.setAttribute('aria-expanded', String(visible)); };
    const setActive = index => {
      active = index;
      [...list.children].forEach((li, i) => li.setAttribute('aria-selected', String(i === index)));
      list.children[index]?.scrollIntoView({block: 'nearest'});
    };
    const highlight = (text, query) => {
      // Bold the typed words (accent-insensitive), built with text nodes only.
      const frag = document.createDocumentFragment();
      const words = fold(query).split(/\s+/).filter(w => w.length > 1);
      const folded = fold(text);
      let i = 0;
      while (i < text.length) {
        const hit = words.map(w => ({w, at: folded.indexOf(w, i)})).filter(h => h.at >= 0).sort((a, b) => a.at - b.at)[0];
        if (!hit) { frag.append(text.slice(i)); break; }
        if (hit.at > i) frag.append(text.slice(i, hit.at));
        frag.append(el('mark', null, text.slice(hit.at, hit.at + hit.w.length)));
        i = hit.at + hit.w.length;
      }
      return frag;
    };
    const message = (text, cls = '') => { list.replaceChildren(el('li', `loc-empty ${cls}`, text)); items = []; show(true); };
    const render = query => {
      list.replaceChildren();
      items.forEach((place, index) => {
        const li = el('li', 'loc-row');
        li.setAttribute('role', 'option');
        li.id = `${list.id || 'loc'}-opt-${index}`;
        const ico = el('span', 'loc-ico'); ico.append(icon('map-pin'));
        const body = el('span', 'loc-text');
        const title = el('b'); title.append(highlight(place.name, query));
        body.append(title, el('small', null, place.address || ''));
        li.append(ico, body);
        li.addEventListener('mousedown', event => event.preventDefault());  // keep focus in the input
        li.addEventListener('click', () => pick(index));
        list.append(li);
      });
      paintIcons();
      show(true);
      setActive(-1);
    };
    const pick = index => {
      const place = items[index];
      if (!place) return;
      show(false);
      onPick(place);
    };
    const run = debounce(async () => {
      const query = input.value.trim();
      controller?.abort();
      if (query.length < 2) { show(false); return; }
      controller = new AbortController();
      list.replaceChildren(...[0, 1, 2].map(() => el('li', 'loc-skeleton')));
      show(true);
      try {
        items = await searchPlaces(query, near?.(), controller.signal);
        if (input.value.trim() !== query) return;
        if (items.length) render(query); else message('Không tìm thấy địa chỉ phù hợp. Thử thêm tên đường, phường hoặc quận, hoặc chọn trên bản đồ.');
      } catch (error) {
        if (error.name === 'AbortError') return;
        message(error.message !== 'search' ? error.message : 'Chưa tìm được lúc này. Bạn có thể kéo bản đồ để chọn vị trí.', 'is-error');
      }
    }, 280);
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-expanded', 'false');
    if (list.id) input.setAttribute('aria-controls', list.id);
    input.addEventListener('input', () => { if (clear) clear.hidden = !input.value; run(); });
    input.addEventListener('keydown', event => {
      const count = items.length;
      if (event.key === 'ArrowDown' && count) { event.preventDefault(); setActive((active + 1) % count); }
      else if (event.key === 'ArrowUp' && count) { event.preventDefault(); setActive((active - 1 + count) % count); }
      else if (event.key === 'Enter') { event.preventDefault(); if (count) pick(active >= 0 ? active : 0); }
      else if (event.key === 'Escape' && !list.hidden) { event.stopPropagation(); show(false); }
      if (active >= 0) input.setAttribute('aria-activedescendant', list.children[active]?.id || ''); else input.removeAttribute('aria-activedescendant');
    });
    clear?.addEventListener('click', () => { input.value = ''; clear.hidden = true; show(false); input.focus(); });
    return {close: () => show(false)};
  }

  // ---------------------------------------------------------------- map with a fixed centre pin
  async function createPinMap(container, source, {lat, lng, zoom = 17, onPlace}) {
    const L = await loadLeaflet(source);
    const map = L.map(container, {zoomControl: false, attributionControl: true}).setView([lat, lng], zoom);
    window.addBaseTiles ? window.addBaseTiles(map) : L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19}).addTo(map);
    if (window.matchMedia('(pointer: fine)').matches) L.control.zoom({position: 'bottomright'}).addTo(map);
    const frame = container.closest('[data-pin-frame]') || container.parentElement;
    let accuracy = null, seq = 0;
    const lookup = debounce(async () => {
      const c = map.getCenter(), mine = ++seq;
      onPlace?.({lat: c.lat, lng: c.lng, loading: true});
      const place = await reverse(c.lat.toFixed(6), c.lng.toFixed(6));
      if (mine === seq) onPlace?.({lat: c.lat, lng: c.lng, place});
    }, 450);
    map.on('movestart', () => frame.classList.add('is-moving'));
    map.on('moveend', () => { frame.classList.remove('is-moving'); lookup(); });
    lookup();
    return {
      map,
      center: () => map.getCenter(),
      moveTo(nextLat, nextLng, nextZoom = 17) { map.setView([nextLat, nextLng], nextZoom, {animate: true}); },
      showAccuracy(aLat, aLng, meters) {
        accuracy?.remove();
        if (meters > 30) accuracy = L.circle([aLat, aLng], {radius: Math.min(meters, 3000), color: '#ff6b35', weight: 1, fillOpacity: 0.08, interactive: false}).addTo(map);
      },
      refresh: () => map.invalidateSize(),
    };
  }

  const describe = place => (place?.title ? {title: place.title, sub: place.address || ''} : null);
  const shortLabel = (title, sub) => {
    const first = (sub || '').split(',')[0].trim();
    return first && first !== title ? `${title}, ${first}` : title;
  };

  async function useDevice(help, retryText) {
    if (!window.DavidGeo) throw {reason: 'unsupported'};
    return window.DavidGeo.locate({onRetry: () => { if (help) help.textContent = retryText; }});
  }

  // ================================================================= header dialog
  function bootDialog(modal) {
    const source = modal.dataset;
    const fallback = {lat: Number(source.defaultLat), lng: Number(source.defaultLng)};
    const views = {list: modal.querySelector('[data-view="list"]'), map: modal.querySelector('[data-view="map"]')};
    const query = modal.querySelector('[data-loc-query]');
    const home = modal.querySelector('[data-loc-home]');
    const help = modal.querySelector('[data-location-help]');
    const placeTitle = modal.querySelector('[data-loc-place-title]');
    const placeSub = modal.querySelector('[data-loc-place-sub]');
    const confirm = modal.querySelector('[data-loc-confirm]');
    let pinMap = null, chosen = null, presetName = null;

    const near = () => window.DavidGeo?.current() || null;
    const showView = name => {
      Object.entries(views).forEach(([key, view]) => { view.hidden = key !== name; });
      modal.classList.toggle('is-map', name === 'map');
      if (name === 'map') setTimeout(() => pinMap?.refresh(), 60);
    };

    function apply(lat, lng, label) {
      window.DavidGeo?.remember(lat, lng, 0, {label, manual: true});
      const recent = (local.get(RECENT_KEY) || []).filter(p => Math.abs(p.lat - lat) > 0.0004 || Math.abs(p.lng - lng) > 0.0004);
      recent.unshift({lat: Number(lat.toFixed(6)), lng: Number(lng.toFixed(6)), title: label, sub: chosen?.sub || ''});
      local.set(RECENT_KEY, recent.slice(0, 5));
      confirm.disabled = true;
      confirm.textContent = 'Đang cập nhật…';
      location.reload();
    }

    async function openMap(lat, lng, {accuracy = 0, name = null} = {}) {
      presetName = name;
      showView('map');
      placeTitle.textContent = name?.title || 'Đang xác định địa chỉ…';
      placeSub.textContent = name?.sub || '';
      confirm.disabled = true;
      try {
        if (!pinMap) {
          pinMap = await createPinMap(modal.querySelector('[data-loc-map]'), source, {lat, lng, onPlace: ({lat: pLat, lng: pLng, place, loading}) => {
            chosen = {lat: pLat, lng: pLng, title: chosen?.title, sub: chosen?.sub};
            if (loading) { modal.querySelector('.loc-place').classList.add('is-loading'); return; }
            modal.querySelector('.loc-place').classList.remove('is-loading');
            // Right after picking a search result keep its name; once the map is moved, show the pin's street.
            const named = presetName || describe(place) || {title: `Vị trí đã ghim (${pLat.toFixed(5)}, ${pLng.toFixed(5)})`, sub: 'Chưa có tên đường cho điểm này'};
            presetName = null;
            chosen = {lat: pLat, lng: pLng, ...named};
            placeTitle.textContent = named.title;
            placeSub.textContent = named.sub;
            confirm.disabled = false;
          }});
        } else {
          pinMap.moveTo(lat, lng);
        }
        pinMap.showAccuracy(lat, lng, accuracy);
      } catch {
        placeTitle.textContent = 'Không tải được bản đồ';
        placeSub.textContent = 'Kiểm tra kết nối mạng rồi thử lại, hoặc chọn một địa chỉ trong danh sách.';
      }
    }

    // search
    attachSearch({
      input: query, list: modal.querySelector('[data-loc-results]'), clear: modal.querySelector('[data-loc-clear]'), near,
      onToggle: visible => { home.hidden = visible; },
      onPick: place => openMap(place.lat, place.lng, {name: {title: place.name, sub: place.address}}),
    });

    // current position
    modal.querySelector('[data-loc-gps]').addEventListener('click', async event => {
      const button = event.currentTarget;
      button.disabled = true;
      button.classList.add('is-busy');
      help.textContent = 'Đang lấy vị trí của bạn…';
      try {
        const fix = await useDevice(help, window.DavidGeo?.RETRY_TEXT);
        help.textContent = '';
        await openMap(fix.lat, fix.lng, {accuracy: fix.accuracy});
      } catch (error) {
        help.textContent = window.DavidGeo ? window.DavidGeo.explain(error?.reason) : 'Trình duyệt chưa hỗ trợ định vị.';
      } finally {
        button.disabled = false;
        button.classList.remove('is-busy');
      }
    });
    modal.querySelector('[data-loc-map-gps]').addEventListener('click', async () => {
      try {
        const fix = await useDevice(null, '');
        pinMap?.moveTo(fix.lat, fix.lng);
        pinMap?.showAccuracy(fix.lat, fix.lng, fix.accuracy);
      } catch (error) {
        placeSub.textContent = window.DavidGeo?.explain(error?.reason) || '';
      }
    });
    modal.querySelector('[data-loc-open-map]').addEventListener('click', () => {
      const here = near() || fallback;
      openMap(here.lat, here.lng);
    });
    modal.querySelector('[data-loc-back]').addEventListener('click', () => { showView('list'); query.focus(); });
    confirm.addEventListener('click', () => { if (chosen) apply(chosen.lat, chosen.lng, shortLabel(chosen.title, chosen.sub)); });

    // saved addresses + recent places
    function placeRow(place, iconName, onClick) {
      const button = el('button', 'loc-row');
      button.type = 'button';
      const ico = el('span', 'loc-ico'); ico.append(icon(iconName));
      const body = el('span', 'loc-text');
      body.append(el('b', null, place.title), el('small', null, place.sub || ''));
      button.append(ico, body);
      button.addEventListener('click', onClick);
      return button;
    }
    const savedNode = document.getElementById('savedPlaces');
    const saved = savedNode ? JSON.parse(savedNode.textContent) : [];
    const savedList = modal.querySelector('[data-loc-saved]');
    if (savedList && saved.length) {
      savedList.closest('[data-loc-saved-section]').hidden = false;
      saved.forEach(p => savedList.append(placeRow({title: p.label, sub: p.address}, p.label.toLowerCase().includes('công ty') || p.label.toLowerCase().includes('văn phòng') ? 'briefcase' : 'house',
        () => { chosen = {sub: p.address}; apply(p.lat, p.lng, shortLabel(p.label, p.address)); })));
    }
    const recentList = modal.querySelector('[data-loc-recent]');
    function renderRecent() {
      const recent = local.get(RECENT_KEY) || [];
      recentList.replaceChildren(...recent.map(p => placeRow(p, 'history', () => { chosen = {sub: p.sub}; apply(p.lat, p.lng, p.title); })));
      recentList.closest('[data-loc-recent-section]').hidden = !recent.length;
      paintIcons();
    }

    modal.addEventListener('show.bs.modal', () => {
      renderRecent();
      showView('list');
      help.textContent = '';
      const loc = near();
      modal.querySelector('[data-loc-current]').textContent = loc?.label ? `Đang giao đến: ${loc.label}` : 'Định vị nhanh bằng GPS hoặc Wi‑Fi của thiết bị';
    });
    modal.addEventListener('shown.bs.modal', () => { if (window.matchMedia('(pointer: fine)').matches) query.focus(); });
    paintIcons();
  }

  // ================================================================= address book: map picker inside the form
  function bootAddressPicker(box) {
    const form = box.closest('form');
    const source = box.dataset;
    const latInput = form.querySelector('[name="latitude"]');
    const lngInput = form.querySelector('[name="longitude"]');
    const street = form.querySelector('[name="street"]');
    const district = form.querySelector('[name="district"]');
    const status = box.querySelector('[data-ap-status]');
    const isNew = source.mode === 'new';
    [street, district].forEach(input => input?.addEventListener('input', () => { input.dataset.touched = '1'; }));
    let pinMap = null, skipFill = false;

    const start = () => {
      const lat = Number(latInput.value), lng = Number(lngInput.value);
      if (!isNew && Number.isFinite(lat) && Number.isFinite(lng)) return {lat, lng};
      return window.DavidGeo?.current() || {lat: Number(source.defaultLat), lng: Number(source.defaultLng)};
    };

    function fill(place) {
      if (!place || skipFill) { skipFill = false; return; }
      if (street && (!street.value || !street.dataset.touched) && place.street) street.value = place.street;
      if (district && (!district.value || !district.dataset.touched) && place.district) district.value = place.district;
    }

    const initial = start();
    createPinMap(box.querySelector('[data-ap-map]'), source, {lat: initial.lat, lng: initial.lng, onPlace: ({lat, lng, place, loading}) => {
      latInput.value = lat.toFixed(7);
      lngInput.value = lng.toFixed(7);
      if (loading) { status.textContent = 'Đang xác định địa chỉ của ghim…'; return; }
      status.textContent = place?.title ? `Ghim tại: ${shortLabel(place.title, place.address)}` : 'Đã ghim vị trí (chưa có tên đường cho điểm này, bạn nhập địa chỉ cụ thể bên dưới).';
      // Editing an existing address: keep the saved street text on the first load.
      if (!isNew && !pinMap) return;
      fill(place);
    }}).then(created => { pinMap = created; }).catch(() => { status.textContent = 'Không tải được bản đồ. Tọa độ hiện tại vẫn được giữ nguyên.'; });

    attachSearch({
      input: box.querySelector('[data-ap-query]'), list: box.querySelector('[data-ap-results]'), clear: box.querySelector('[data-ap-clear]'),
      near: () => (pinMap ? pinMap.center() : initial),
      onPick: place => {
        box.querySelector('[data-ap-query]').value = place.name;
        if (street) { street.value = place.name === place.street ? place.street : `${place.name}, ${place.street}`.replace(/, $/, ''); street.dataset.touched = ''; }
        if (district && place.district) district.value = place.district;
        skipFill = true;  // keep the picked place's name instead of the reverse-geocoded one
        pinMap?.moveTo(place.lat, place.lng, 18);
      },
    });
    box.querySelector('[data-ap-gps]').addEventListener('click', async event => {
      const button = event.currentTarget;
      button.disabled = true;
      status.textContent = 'Đang lấy vị trí của bạn…';
      try {
        const fix = await useDevice(status, window.DavidGeo?.RETRY_TEXT);
        if (street) street.dataset.touched = '';
        if (district) district.dataset.touched = '';
        pinMap?.moveTo(fix.lat, fix.lng, 18);
        pinMap?.showAccuracy(fix.lat, fix.lng, fix.accuracy);
      } catch (error) {
        status.textContent = window.DavidGeo ? window.DavidGeo.explain(error?.reason) : 'Trình duyệt chưa hỗ trợ định vị.';
      } finally {
        button.disabled = false;
      }
    });
    box.querySelector('[data-ap-query]').addEventListener('keydown', event => { if (event.key === 'Enter') event.preventDefault(); });
    // New address: when the visit's GPS fix arrives (geo.js locates on every visit), put the pin where the visitor is,
    // unless they already moved it or searched for a place themselves.
    if (isNew && !window.DavidGeo?.current()) {
      let moved = false;
      box.querySelector('[data-ap-map]').addEventListener('pointerdown', () => { moved = true; });
      box.querySelector('[data-ap-query]').addEventListener('input', () => { moved = true; });
      window.addEventListener('davidfood:location', event => {
        if (moved || !pinMap || !event.detail) return;
        pinMap.moveTo(event.detail.lat, event.detail.lng, 18);
      }, {once: true});
    }
    paintIcons();
  }

  function boot() {
    const modal = document.querySelector('[data-location-picker]');
    if (modal) bootDialog(modal);
    document.querySelectorAll('[data-address-picker]').forEach(bootAddressPicker);
  }
  window.DavidPicker = {loadLeaflet, createPinMap, attachSearch, searchPlaces};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
