// Checkout page: re-price the order as the customer changes address, voucher or payment method,
// and show the VietQR for exactly the amount to pay (like the payment step of food delivery apps).
(() => {
  const form = document.getElementById('checkoutForm');
  if (!form || !form.dataset.quoteUrl) return;
  const address = form.querySelector('[name=address]');
  const methods = [...form.querySelectorAll('[name=method]')];  // radio cards: cash / bank transfer (/ demo wallet)
  const method = { get value() { return (methods.find(m => m.checked || m.tagName === 'SELECT') || {}).value || ''; } };
  const voucher = form.querySelector('[name=voucher]');
  const qrPanel = document.getElementById('qrPanel');
  const qrHint = document.getElementById('qrHint');

  // Vouchers, like food apps: one DavidFood code + one shop code + one free-delivery code can be stacked.
  // The real form field `voucher` keeps the chosen codes (comma-separated); the visible box is for typing a new one.
  let message = null, list = null, typed = null, codes = [], open = {};
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const GROUPS = [['platform', 'Mã của DavidFood', 'percent'], ['shop', 'Mã của quán', 'store'], ['ship', 'Mã miễn phí giao hàng', 'truck']];

  function card(v) {
    const note = v.usable ? `Giảm <b>${esc(v.amount_text)}</b> cho đơn này${v.capped ? ' (đã đạt mức tối đa)' : ''}` : esc(v.reason);
    return `<button type="button" class="voucher-opt${v.usable ? '' : ' disabled'}${v.selected ? ' applied' : ''}" data-code="${esc(v.code)}" data-group="${v.group}"${v.usable || v.selected ? '' : ' disabled'} aria-pressed="${v.selected}">
      <span class="voucher-badge">${esc(v.headline)}</span>
      <span class="voucher-info"><span class="voucher-code">${esc(v.code)}${v.best && !v.selected ? '<em>Tiết kiệm nhất</em>' : ''}</span>
        <small>${esc(v.terms)}</small><small class="${v.usable ? 'voucher-save' : 'voucher-why'}">${note}</small></span>
      <span class="voucher-action">${v.selected ? '<span class="voucher-tick">✓</span>Bỏ chọn' : (v.usable ? 'Chọn' : '')}</span></button>`;
  }

  function renderVouchers(q) {
    if (!list) return;
    const all = q.vouchers || [];
    list.hidden = !all.length;
    if (!all.length) return;
    list.innerHTML = `<p class="voucher-list-title"><i data-lucide="ticket-percent"></i> Mã giảm giá của bạn <small>chọn mỗi loại 1 mã, dùng cùng lúc được</small></p>` +
      GROUPS.map(([group, title, icon]) => {
        const items = all.filter(v => v.group === group);
        if (!items.length) return '';
        const usable = items.filter(v => v.usable).length;
        const shown = open[group] ? items : items.slice(0, 3);
        const chosen = items.find(v => v.selected);
        return `<section class="voucher-group" data-g="${group}"><h4><i data-lucide="${icon}"></i>${title}<small>${chosen ? `Đang dùng ${esc(chosen.code)} · −${esc(chosen.amount_text)}` : `${usable}/${items.length} mã dùng được`}</small></h4>` +
          shown.map(card).join('') +
          (items.length > 3 ? `<button type="button" class="btn btn-white btn-sm voucher-more" data-more="${group}">${open[group] ? 'Thu gọn' : `Xem thêm ${items.length - 3} mã`}</button>` : '') +
          `</section>`;
      }).join('');
    if (window.lucide) lucide.createIcons();
  }

  function renderLines(q) {
    const box = document.querySelector('[data-discount-lines]');
    if (box) box.innerHTML = (q.applied || []).map(a =>
      `<div class="summary-row discount-row"><span>${esc(a.label)} <span class="voucher-chip">${esc(a.code)}</span></span><strong>−${esc(a.amount_text)}</strong></div>`).join('');
  }

  if (voucher) {
    voucher.type = 'hidden';
    const row = document.createElement('div');
    row.className = 'voucher-apply';
    voucher.parentNode.insertBefore(row, voucher);
    typed = document.createElement('input');
    typed.className = 'form-control';
    typed.placeholder = 'Nhập mã giảm giá';
    typed.setAttribute('aria-label', 'Nhập mã giảm giá');
    typed.maxLength = 30;
    row.appendChild(typed);
    const apply = document.createElement('button');
    apply.type = 'button';
    apply.className = 'btn btn-outline';
    apply.textContent = 'Áp dụng';
    row.appendChild(apply);
    message = document.createElement('p');
    message.className = 'voucher-message';
    message.hidden = true;
    row.after(message);
    list = document.createElement('div');
    list.className = 'voucher-list';
    list.hidden = true;
    message.after(list);
    codes = voucher.value.split(',').map(c => c.trim().toUpperCase()).filter(Boolean);
    const applyTyped = () => { const code = typed.value.trim().toUpperCase(); if (code) refresh([...codes, code]); };
    apply.addEventListener('click', applyTyped);
    typed.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); applyTyped(); }  // apply the code instead of placing the order
    });
    list.addEventListener('click', event => {
      const more = event.target.closest('[data-more]');
      if (more) { open[more.dataset.more] = !open[more.dataset.more]; refresh(codes); return; }
      const opt = event.target.closest('[data-code]');
      if (!opt || opt.disabled) return;
      const code = opt.dataset.code;
      // tap a selected code to remove it; tap another code of the same group to swap (the server keeps the last one)
      refresh(opt.classList.contains('applied') ? codes.filter(c => c !== code) : [...codes, code]);
    });
  }

  const setText = (key, value) => document.querySelectorAll(`[data-quote="${key}"]`).forEach(el => {
    el.textContent = value ?? el.dataset.empty ?? '';
  });

  function render(q) {
    ['subtotal_text', 'fee_text', 'discount_text', 'total_text'].forEach(key => setText(key, q[key]));
    const addressError = document.querySelector('[data-quote="address_error"]');
    if (addressError) { addressError.textContent = q.address_error; addressError.hidden = !q.address_error; }
    const discountRow = document.querySelector('[data-quote-row="discount"]');
    if (discountRow) discountRow.hidden = !q.discount;
    codes = q.codes || [];
    if (voucher) voucher.value = codes.join(',');
    if (typed && codes.includes(typed.value.trim().toUpperCase())) typed.value = '';
    renderLines(q);
    renderVouchers(q);
    if (message) {
      message.textContent = q.voucher.message;
      message.hidden = !q.voucher.message;
      message.classList.toggle('ok', q.voucher.ok);
    }
    if (!qrPanel) return;
    qrPanel.hidden = !q.qr;
    if (qrHint) qrHint.hidden = !!q.qr;
    if (!q.qr) return;
    qrPanel.querySelectorAll('[data-qr]').forEach(el => {
      if (el.tagName === 'IMG') {
        if (el.getAttribute('src') !== q.qr.qr_url) {  // new amount: try the per-order QR again (app.js falls back if it fails)
          el.dataset.fallback = q.qr.static_qr || '';
          const note = qrPanel.querySelector('.qr-fallback-note');
          if (note) note.hidden = true;
          el.src = q.qr.qr_url;
        }
      } else el.textContent = q.qr[el.dataset.qr];
    });
    qrPanel.querySelectorAll('[data-qr-copy]').forEach(button => {
      button.dataset.copy = q.qr[button.dataset.qrCopy];
      button.textContent = 'Sao chép';
    });
  }

  let pending = null;
  async function refresh(wanted) {
    const chosen = Array.isArray(wanted) ? wanted : codes;   // called by listeners with an Event: keep the current codes
    const params = new URLSearchParams({
      address: address ? address.value : '', method: method ? method.value : '', voucher: chosen.join(','),
    });
    if (pending) pending.abort();
    pending = new AbortController();
    try {
      const response = await fetch(`${form.dataset.quoteUrl}?${params}`, { headers: { Accept: 'application/json' }, signal: pending.signal });
      if (response.ok) render(await response.json());
    } catch (error) {
      if (error.name !== 'AbortError') console.warn('Không tính lại được tổng tiền', error);
    }
  }

  [address, ...methods].forEach(field => field && field.addEventListener('change', () => refresh()));
  refresh();  // first load: list the customer's vouchers (and re-check a code kept after a failed submit)
})();
