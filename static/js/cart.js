// Add to cart without leaving the page, like ShopeeFood / GrabFood: pick several dishes from one restaurant,
// watch the floating cart bar grow, then pay once. A dish from another restaurant asks before emptying the cart.
(() => {
  const bar = document.querySelector('[data-cart-bar]');
  let quantities = {};
  try { quantities = JSON.parse((bar && bar.dataset.quantities) || '{}'); } catch (e) { quantities = {}; }

  const escape = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const toast = (icon, title) => window.Swal
    ? Swal.fire({toast: true, position: 'top-end', icon, title, timer: 2200, showConfirmButton: false})
    : null;

  // "+" buttons of dishes already in the cart show how many were picked.
  function badges() {
    document.querySelectorAll('form[data-add-cart]').forEach(form => {
      const button = form.querySelector('.add-button');
      if (!button) return;
      const qty = quantities[form.dataset.dish] || 0;
      let badge = button.querySelector('.in-cart');
      if (qty) {
        if (!badge) { badge = document.createElement('span'); badge.className = 'in-cart'; button.appendChild(badge); }
        badge.textContent = qty;
        button.classList.add('has-qty');
      } else if (badge) {
        badge.remove();
        button.classList.remove('has-qty');
      }
    });
  }

  function render(cart) {
    quantities = cart.quantities || {};
    document.querySelectorAll('.cart-link b').forEach(el => { el.textContent = cart.count; });
    document.querySelectorAll('.cart-link').forEach(el => el.setAttribute('aria-label', `Giỏ hàng, ${cart.count} món`));
    if (bar) {
      bar.hidden = !cart.count;
      bar.querySelectorAll('[data-cart-bar="count"]').forEach(el => { el.textContent = cart.count; });
      bar.querySelector('[data-cart-bar="restaurant"]').textContent = cart.restaurant;
      bar.querySelector('[data-cart-bar="subtotal"]').textContent = cart.subtotal_text;
      if (cart.restaurant_slug) bar.querySelector('[data-cart-bar="menu"]').href = `/nha-hang/${cart.restaurant_slug}/`;
      bar.classList.remove('bump'); void bar.offsetWidth; bar.classList.add('bump');
    }
    document.body.classList.toggle('has-cart-bar', Boolean(bar && cart.count));
    badges();
  }

  // "<b>Cơm gà</b> (và 2 món khác) của <b>Bếp Mẹ Nấu</b>" / "<b>Phở bò</b> của <b>Phở Hà Nội 24H</b>".
  // Names come from the server; the page itself (cart bar, dish card) fills any gap so the text never says "undefined".
  function describe(form, out) {
    const text = selector => {
      const el = typeof selector === 'string' ? document.querySelector(selector) : selector;
      return el ? el.textContent.trim() : '';
    };
    const card = form.closest('.food-card, .recommendation-item, .detail-info, article');
    const items = Array.isArray(out.current_items) ? out.current_items.filter(Boolean) : [];
    const currentShop = out.current_restaurant || text('[data-cart-bar="restaurant"]');
    const nextDish = out.new_dish || text(card && card.querySelector('.food-name, h1'));
    const nextShop = out.new_restaurant || text(card && card.querySelector('.restaurant-line, .restaurant-link'));
    const bold = value => `<b>${escape(value)}</b>`;
    let current = items.length ? bold(items[0]) + (items.length > 1 ? ` (và ${items.length - 1} món khác)` : '') : 'các món trong giỏ';
    current += currentShop ? ` của ${bold(currentShop)}` : ' của nhà hàng khác';
    let next = nextDish ? bold(nextDish) : 'món này';
    next += nextShop ? ` của ${bold(nextShop)}` : '';
    return {current, next};
  }

  // After adding a dish, invite the customer to pick more from the SAME restaurant (same order, one delivery fee):
  // on the dish page this scrolls to "Đặt thêm món của …", elsewhere it opens the restaurant's menu.
  function offerMore(form, out) {
    const slug = out.cart && out.cart.restaurant_slug;
    const section = document.getElementById('dat-them');
    const onMenu = slug && window.location.pathname === `/nha-hang/${slug}/`;
    if (!slug || onMenu || form.closest('#dat-them') || !window.Swal) { toast('success', `Đã thêm ${out.dish} vào giỏ`); return; }
    Swal.fire({toast: true, position: 'top-end', icon: 'success', title: `Đã thêm ${out.dish} vào giỏ`,
      text: `Đặt thêm món của ${out.cart.restaurant}?`, showConfirmButton: true, confirmButtonText: 'Chọn thêm món',
      showCloseButton: true, timer: 6000, timerProgressBar: true, confirmButtonColor: '#ff6b35'})
      .then(answer => {
        if (!answer.isConfirmed) return;
        if (section) section.scrollIntoView({behavior: 'smooth', block: 'start'});
        else window.location.href = `/nha-hang/${slug}/`;
      });
  }

  async function send(form, replace) {
    const data = new FormData(form);
    if (replace) data.set('replace', 'yes');
    const buttons = form.querySelectorAll('button');
    buttons.forEach(b => { b.disabled = true; });
    try {
      const res = await fetch(form.action, {method: 'POST', body: data, credentials: 'same-origin',
        headers: {'Accept': 'application/json', 'X-Requested-With': 'fetch'}});
      if (res.redirected) { window.location.href = res.url; return; }  // not logged in: go to the login page
      if (!(res.headers.get('Content-Type') || '').includes('application/json')) { form.submit(); return; }
      const out = await res.json();
      if (out.ok) {
        render(out.cart);
        if (form.closest('[data-reload-on-add]')) { window.location.reload(); return; }  // cart page: show the new line and totals
        offerMore(form, out);
        return;
      }
      if (out.need_replace && window.Swal) {
        const names = describe(form, out);
        const answer = await Swal.fire({
          icon: 'question', title: 'Đổi sang nhà hàng khác?',
          html: `Bạn đang đặt ${names.current}.<br>Mỗi đơn chỉ đặt từ một nhà hàng. ` +
                `Bạn có muốn <b>xóa giỏ hàng</b> để đặt ${names.next} không?`,
          showCancelButton: true, confirmButtonText: 'Xóa giỏ & đặt món mới', cancelButtonText: 'Giữ giỏ hiện tại',
          confirmButtonColor: '#ff6b35', reverseButtons: true});
        if (answer.isConfirmed) { buttons.forEach(b => { b.disabled = false; }); await send(form, true); }
        return;
      }
      toast('error', out.error || 'Không thêm được món, vui lòng thử lại.');
    } catch (e) {
      form.submit();  // network or script problem: fall back to the normal form post
    } finally {
      buttons.forEach(b => { b.disabled = false; });
    }
  }

  document.addEventListener('submit', event => {
    const form = event.target.closest('form[data-add-cart]');
    if (!form) return;
    event.preventDefault();
    send(form, false);
  });

  // The "replace cart" checkbox on the dish page is only needed without JavaScript; the dialog asks instead.
  document.querySelectorAll('form[data-add-cart] input[name="replace"]').forEach(input => {
    const holder = input.closest('details') || input.closest('label');
    if (holder) holder.hidden = true;
  });
  document.body.classList.toggle('has-cart-bar', Boolean(bar && !bar.hidden));
  badges();
})();
