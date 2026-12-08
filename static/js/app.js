(() => {
  if (window.lucide) lucide.createIcons();
  // On phones the on-screen keyboard pushes fixed bars (bottom nav, chat button) up over the form: hide them while typing.
  const typing = () => document.body.classList.toggle('typing', Boolean(document.activeElement?.matches('input:not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button]):not([type=file]), textarea, select')));
  // Bring the bars back only once the finger is lifted: if they reappeared between press and release, a tap on a
  // button at the bottom of the screen (e.g. "Xác thực") would land on the bottom nav instead.
  let pressed = false, restore;
  document.addEventListener('pointerdown', () => { pressed = true; }, true);
  document.addEventListener('pointerup', () => { pressed = false; }, true);
  document.addEventListener('pointercancel', () => { pressed = false; }, true);
  const later = () => { clearTimeout(restore); restore = setTimeout(() => (pressed ? later() : typing()), 350); };
  document.addEventListener('focusin', () => {  // focus moving onto a button must not bring the bars back mid-tap
    if (document.activeElement?.matches('input, textarea, select')) { clearTimeout(restore); typing(); } else later();
  });
  document.addEventListener('focusout', later);
  // Small tables become stacked cards on phones (CSS); each cell gets its column name as a label.
  document.querySelectorAll('table.table:not(.credits-table)').forEach(table => {
    const heads = [...table.querySelectorAll('thead th')].map(th => th.textContent.trim());
    table.querySelectorAll('tbody tr').forEach(row => [...row.children].forEach((cell, i) => {
      if (!cell.hasAttribute('colspan') && heads[i]) cell.dataset.label = heads[i];
    }));
    table.classList.add('table-cards');
  });
  document.querySelectorAll('[data-quantity]').forEach(container => {
    const input = container.querySelector('input');
    container.querySelectorAll('button').forEach(button => button.addEventListener('click', () => {
      input.value = Math.max(1, Math.min(99, Number(input.value || 1) + Number(button.dataset.step)));
      input.dispatchEvent(new Event('change'));
    }));
  });
  document.querySelectorAll('form[data-confirm]').forEach(form => form.addEventListener('submit', async event => {
    if (form.dataset.confirmed === 'yes') return;
    event.preventDefault();
    const result = window.Swal ? await Swal.fire({title: form.dataset.confirm, text:'Vui lòng kiểm tra trước khi xác nhận.', icon:'question', showCancelButton:true, confirmButtonText:'Xác nhận', cancelButtonText:'Quay lại', confirmButtonColor:'#ff6b35'}) : {isConfirmed: confirm(form.dataset.confirm)};
    if (result.isConfirmed) { form.dataset.confirmed = 'yes'; form.requestSubmit(event.submitter); }
  }));
  document.querySelectorAll('input[type=file]').forEach(input => input.addEventListener('change', () => {
    if (!input.files[0] || !input.files[0].type.startsWith('image/')) return;
    let preview = input.parentElement.querySelector('.image-preview');
    if (!preview) { preview = document.createElement('img'); preview.className = 'image-preview'; preview.alt = 'Xem trước ảnh'; input.parentElement.appendChild(preview); }
    preview.src = URL.createObjectURL(input.files[0]);
  }));
  document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(button.dataset.copy); button.textContent = 'Đã sao chép'; }
    catch { button.textContent = button.dataset.copy; }
  }));
  // Payment QR: if the per-order VietQR (img.vietqr.io) cannot load, show the account's own static QR instead.
  const useFallback = img => {
    if (!img.dataset.fallback || img.getAttribute('src') === img.dataset.fallback || !img.getAttribute('src')) return;
    img.src = img.dataset.fallback;
    const note = img.parentElement.querySelector('.qr-fallback-note');
    if (note) note.hidden = false;
  };
  document.addEventListener('error', event => { if (event.target.matches?.('img[data-fallback]')) useFallback(event.target); }, true);
  document.querySelectorAll('img[data-fallback]').forEach(img => { if (img.complete && !img.naturalWidth) useFallback(img); });
  document.querySelector('[data-filter-toggle]')?.addEventListener('click', () => document.querySelector('.filter-panel').classList.toggle('open'));
  const recommendationForm = document.querySelector('.recommendation-form form');
  if (recommendationForm) {
    const latitude = recommendationForm.querySelector('input[name="latitude"]');
    const longitude = recommendationForm.querySelector('input[name="longitude"]');
    if (latitude && longitude) {
      const locationButton = document.createElement('button');
      locationButton.type = 'button';
      locationButton.className = 'btn btn-white w-100';
      locationButton.textContent = 'Dùng vị trí hiện tại';
      const locationStatus = document.createElement('p');
      locationStatus.className = 'muted';
      locationStatus.setAttribute('role', 'status');
      locationStatus.setAttribute('aria-live', 'polite');
      locationButton.addEventListener('click', () => {
        if (!window.DavidGeo) { locationStatus.textContent = 'Trình duyệt không hỗ trợ lấy vị trí.'; return; }
        locationButton.disabled = true;
        locationStatus.textContent = 'Đang lấy vị trí...';
        DavidGeo.locate({onRetry: () => { locationStatus.textContent = DavidGeo.RETRY_TEXT; }}).then(fix => {
          latitude.value = fix.lat.toFixed(7);
          longitude.value = fix.lng.toFixed(7);
          locationStatus.textContent = 'Đã lấy vị trí. Tọa độ chỉ dùng để tìm gợi ý.';
        }, error => {
          locationStatus.textContent = `${DavidGeo.explain(error?.reason)} Bạn cũng có thể tiếp tục mà không chia sẻ vị trí.`;
        }).finally(() => { locationButton.disabled = false; });
      });
      recommendationForm.prepend(locationStatus);
      recommendationForm.prepend(locationButton);
      // The site already located the visitor on this visit: fill the form with it unless they typed coordinates.
      const fill = loc => {
        if (!loc || latitude.value || longitude.value) return;
        latitude.value = loc.lat.toFixed(7);
        longitude.value = loc.lng.toFixed(7);
        locationStatus.textContent = 'Đang dùng vị trí hiện tại của bạn để gợi ý quán gần.';
      };
      fill(window.DavidGeo?.current());
      window.addEventListener('davidfood:location', event => fill(event.detail));
    }
  }
  const search = document.querySelector('[data-live-search]');
  let timer;
  search?.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { search.closest('form').classList.add('loading'); search.closest('form').requestSubmit(); }, 650); });
  const wizard = document.querySelector('[data-wizard]');
  if (wizard) {
    const sections = [...wizard.querySelectorAll('.wizard-section')], indicators = [...document.querySelectorAll('.wizard-steps>span')];
    let current = sections.findIndex(s => s.querySelector('.errorlist'));
    current = Math.max(0, current);
    const previous = wizard.querySelector('[data-previous]'), next = wizard.querySelector('[data-next]'), submit = wizard.querySelector('[data-wizard-submit]');
    function show() {
      sections.forEach((s, i) => { s.hidden = i !== current; });
      indicators.forEach((s, i) => s.classList.toggle('active', i === current));
      previous.hidden = current === 0; next.hidden = current === sections.length - 1; submit.hidden = current !== sections.length - 1;
      if (current === sections.length - 1) {
        const summary = wizard.querySelector('[data-booking-summary]');
        summary.textContent = [...wizard.querySelectorAll('input:not([type=hidden]),select,textarea')].map(field => {
          const label = wizard.querySelector(`label[for="${field.id}"]`)?.textContent?.trim();
          if (!label) return '';
          const value = field.type === 'checkbox' ? (field.checked ? 'Có' : 'Không') : field.tagName === 'SELECT' ? field.selectedOptions[0]?.text : field.value;
          return label + ': ' + (value || 'Không khai báo');
        }).filter(Boolean).join('\n');
      }
    }
    previous.addEventListener('click', () => { current--; show(); });
    // Live availability check: tell the customer right away when the chef is already booked at that time.
    const startsField = wizard.querySelector('[name=starts_at]'), packageField = wizard.querySelector('[name=package]');
    let slotTimer;
    const slotCheck = async () => {
      if (!wizard.dataset.slotCheck || !startsField) return;
      let box = wizard.querySelector('[data-slot-status]');
      if (!box) {
        box = document.createElement('div'); box.dataset.slotStatus = ''; box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'polite');
        startsField.insertAdjacentElement('afterend', box);
      }
      startsField.setCustomValidity('');
      if (!startsField.value) { box.className = ''; box.textContent = ''; return; }
      try {
        const params = new URLSearchParams({starts_at: startsField.value, package: packageField?.value || ''});
        const data = await (await fetch(`${wizard.dataset.slotCheck}?${params}`, {headers: {'Accept': 'application/json'}})).json();
        if (data.ok === null) return;
        const busy = data.busy.length ? ' Lịch đã kín trong ngày: ' + data.busy.map(b => `${b.from}–${b.to}`).join(', ') + '.' : '';
        box.className = 'slot-status ' + (data.ok ? 'ok' : 'bad');
        box.textContent = data.ok ? data.message + busy : data.message + (data.busy_conflict ? busy : '');
        if (!data.ok) startsField.setCustomValidity(data.message);
      } catch { box.className = ''; box.textContent = ''; /* The server re-checks on submit anyway. */ }
    };
    [startsField, packageField].forEach(field => field?.addEventListener('change', () => { clearTimeout(slotTimer); slotTimer = setTimeout(slotCheck, 250); }));
    if (startsField?.value) slotCheck();
    next.addEventListener('click', () => {
      const invalid = [...sections[current].querySelectorAll('input,select,textarea')].find(field => !field.checkValidity());
      if (invalid) { invalid.reportValidity(); return; }
      current++; show();
    });
    wizard.addEventListener('submit', () => sections.forEach(s => { s.hidden = false; }));
    show();
  }
  const tracker = document.querySelector('[data-order-status]');
  if (tracker) {
    let status = tracker.dataset.currentStatus;
    setInterval(async () => {
      if (document.hidden) return;
      try { const response = await fetch(tracker.dataset.orderStatus, {headers: {'Accept':'application/json'}}); if (!response.ok) return; const data = await response.json(); if (data.status !== status) { location.reload(); } } catch { /* Keep the last rendered timeline while offline. */ }
    }, 12000);
  }
  document.querySelector('[data-print]')?.addEventListener('click', () => window.print());
  // Just signed up: a clear success popup on top of the green message.
  const registered = document.querySelector('[data-registered]');
  if (registered && window.Swal) {
    Swal.fire({icon: 'success', title: 'Đăng ký thành công!', text: registered.dataset.registered.replace(/^Đăng ký thành công!\s*/, ''),
      confirmButtonText: 'Bắt đầu đặt món', confirmButtonColor: '#ff6b35'});
  }
  if (document.body.dataset.authenticated === 'yes') {
    // Poll for notifications; pop a toast for every new one (new order for a restaurant, new booking for a chef...).
    const baseTitle = document.title;
    let since = null;
    const toast = item => {
      const link = item.link && item.link.startsWith('/') && !item.link.startsWith('//') ? item.link : '/thong-bao/';
      if (window.Swal) {
        Swal.fire({toast: true, position: 'top-end', icon: 'info', title: item.title, showConfirmButton: true, confirmButtonText: 'Xem',
          showCloseButton: true, timer: 15000, timerProgressBar: true, confirmButtonColor: '#ff6b35'})
          .then(r => { if (r.isConfirmed) location.href = link; });
      }
      if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {
        try { new Notification('DavidFood', {body: item.title, icon: '/static/icons/icon-192.png'}).onclick = () => { window.focus(); location.href = link; }; } catch { /* Some WebViews lack the constructor. */ }
      }
      if (navigator.vibrate) navigator.vibrate(200);
    };
    const poll = async () => {
      try {
        const response = await fetch('/api/thong-bao/' + (since !== null ? `?since=${since}` : ''), {headers: {'Accept':'application/json'}});
        if (!response.ok) return;
        const data = await response.json();
        const badge = document.querySelector('[data-notification-count]');
        if (badge) { badge.textContent = data.unread; badge.hidden = data.unread === 0; }
        document.title = data.unread ? `(${data.unread}) ${baseTitle}` : baseTitle;
        (data.new || []).forEach(toast);
        since = Math.max(since || 0, data.latest || 0);
      } catch { /* The next poll recovers automatically after connectivity returns. */ }
    };
    poll();
    setInterval(() => { if (!document.hidden) poll(); }, 10000);  // customers too: "shipper is on the way" should pop up quickly
    document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
  }
})();
