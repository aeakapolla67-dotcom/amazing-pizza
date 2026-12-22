function checkCartEmpty() {
  const wrapper = document.getElementById('cart-items-wrapper');
  const empty = document.getElementById('empty-cart-section');
  const items = wrapper ? wrapper.querySelectorAll('.cart-card') : [];
  const btn = document.querySelector('.btn-checkout');
  const summaryItems = document.getElementById('summary-items-list');
  const headerCount = document.querySelector('.cart-count-badge');
  const browseMore = document.getElementById('browse-more-section');

  if (items.length === 0) {
    if (wrapper) wrapper.style.display = 'none';
    if (empty) empty.style.display = 'block';
    if (btn) { btn.classList.add('disabled'); btn.style.pointerEvents = 'none'; }
    if (summaryItems) summaryItems.style.display = 'none';
    if (browseMore) browseMore.style.display = 'none';
    if (headerCount) headerCount.innerHTML = 'สินค้าทั้งหมด <strong>0</strong> รายการ';
  } else {
    if (wrapper) wrapper.style.display = 'block';
    if (empty) empty.style.display = 'none';
    if (btn) { btn.classList.remove('disabled'); btn.style.pointerEvents = ''; }
    if (summaryItems) summaryItems.style.display = 'block';
    if (browseMore) browseMore.style.display = 'block';
  }
}

document.addEventListener('click', function(e) {
  const btn = e.target.closest('.btn-checkout');
  if (btn && btn.classList.contains('disabled')) {
    e.preventDefault();
    e.stopPropagation();
  }
});

function updateCartCount(count) {
  const badges = [
    document.getElementById("cart-count"),
    document.getElementById("miniCartCount"),
    document.getElementById("headerCartCount"),
  ];
  badges.forEach(function (badge) {
    if (!badge) return;
    badge.innerText = count;
    if (typeof badge.animate === "function") {
      badge.animate(
        [{ transform: "scale(1)" }, { transform: "scale(1.3)" }, { transform: "scale(1)" }],
        { duration: 200 }
      );
    }
  });
}

function updateTotal(total) {
  const totalPrice = document.getElementById("total-price");
  if (totalPrice) {
    totalPrice.innerText = Number(total || 0).toFixed(2);
  }
}

function updateSummaryLine(itemId, data) {
  const qtyEl = document.getElementById(`summary-qty-${itemId}`);
  const lineEl = document.getElementById(`summary-linetotal-${itemId}`);
  if (qtyEl) qtyEl.innerText = data.quantity;
  if (lineEl) lineEl.innerText = Number(data.line_total || 0).toFixed(2);
}

function renderBoxFee(itemId, data) {
  const row = document.getElementById(`boxfee-row-${itemId}`);
  if (!row) return;
  const label = document.getElementById(`boxfee-label-${itemId}`);
  const strong = row.querySelector('strong');
  const bp = Number(data.box_price || 0).toFixed(2);
  if (data.with_box) {
    row.style.color = '#16A34A';
    if (label) label.innerHTML = `<i class="bi bi-box-seam"></i> รับกล่อง <span class="text-muted" style="font-size:0.7rem;">(${bp} บ./ชิ้น)</span>`;
    if (strong) strong.innerHTML = `<span id="boxfee-qty-${itemId}">${data.quantity}</span> × <span id="boxfee-unit-${itemId}">${bp}</span> = <span id="boxfee-total-${itemId}">${Number(data.box_fee_total || 0).toFixed(2)}</span> บาท`;
  } else {
    row.style.color = '#9CA3AF';
    if (label) label.innerHTML = `<i class="bi bi-box"></i> ไม่รับกล่อง`;
    if (strong) strong.innerHTML = `<span style="color:#9CA3AF;">—</span>`;
  }
}

function removeSummaryItem(itemId) {
  document.getElementById(`summary-row-${itemId}`)?.remove();
  document.getElementById(`boxfee-row-${itemId}`)?.remove();
}

function updateSummaryItem(itemId, data) {
  updateSummaryLine(itemId, data);
  renderBoxFee(itemId, data);
}

let _togglePending = 0;

// Item ids with a cart request currently in flight — blocks new +/- clicks
// on that same item until the response lands, so a fast double-click can't
// race two requests and leave the displayed total out of sync with the DB.
const _pendingQtyItems = new Set();
const _queuedQty = new Map();
const _qtyCommitted = new Map();

// Cart-wide total/count only ever come from the most recently issued
// mutation. Without this, acting on two different items in quick succession
// (e.g. remove item A, then toggle box on item B) can have the responses
// land out of order, and an older response's total overwrites the newer,
// correct one — leaving the displayed total stuck out of sync with the cart.
let _cartUpdateSeq = 0;

function setCartItemBusy(itemId, busy) {
  const card = document.getElementById(`item-${itemId}`);
  if (!card) return;
  card.classList.toggle('is-updating', !!busy);
  if (busy) card.setAttribute('aria-busy', 'true');
  else card.removeAttribute('aria-busy');
}

function cartJson(res) {
  if (res.status === 401) {
    const err = new Error('unauthorized');
    err.handled = true;
    window.location.href = '/accounts/login/?next=' + encodeURIComponent(window.location.pathname + window.location.search);
    throw err;
  }
  return res.json().catch(function() { return {}; }).then(function(data) {
    if (!res.ok && data && !data.error) {
      data.error = 'อัปเดตตะกร้าไม่สำเร็จ (HTTP ' + res.status + ')';
    }
    return data || {};
  });
}

function cartErrorToast(err) {
  if (err && err.handled) return;
  const msg = (err && err.userMessage) || 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาลองใหม่อีกครั้ง';
  if (typeof showToast === 'function') showToast(msg, 'error');
}

function applyCartTotals(seq, data) {
  if (seq !== _cartUpdateSeq) return;
  updateTotal(data.total);
  updateCartCount(data.cart_count);
}

function apiPost(url, body) {
  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
      'X-CSRFToken': getCSRFToken(),
    },
    body: body ? new URLSearchParams(body) : '',
    keepalive: true,
  });
}

function increaseItem(itemId) {
  if (_pendingQtyItems.has(itemId)) return;
  _pendingQtyItems.add(itemId);
  setCartItemBusy(itemId, true);
  const seq = ++_cartUpdateSeq;
  apiPost(`/cart/increase-ajax/${itemId}/`)
    .then(cartJson)
    .then(function(data) {
      if (!data.success) {
        if (typeof showToast === 'function') showToast(data.error || 'ไม่สามารถเพิ่มจำนวนได้', 'error');
        return;
      }
      applyCartTotals(seq, data);
      if (typeof loadMiniCart === 'function') loadMiniCart();
      const qty = document.getElementById(`qty-${itemId}`);
      const subtotal = document.getElementById(`subtotal-${itemId}`);
      if (qty) setQtyDisplay(itemId, data.quantity);
      _qtyCommitted.set(itemId, data.quantity);
      if (subtotal) subtotal.innerText = Number(data.subtotal).toFixed(2);
      updateSummaryItem(itemId, data);
    })
    .catch(cartErrorToast)
    .finally(function() {
      _pendingQtyItems.delete(itemId);
      setCartItemBusy(itemId, false);
    });
}

function decreaseItem(itemId) {
  if (_pendingQtyItems.has(itemId)) return;
  _pendingQtyItems.add(itemId);
  setCartItemBusy(itemId, true);
  const seq = ++_cartUpdateSeq;
  apiPost(`/cart/decrease-ajax/${itemId}/`)
    .then(cartJson)
    .then(function(data) {
      if (!data.success) {
        if (typeof showToast === 'function') showToast(data.error || 'ไม่สามารถลดจำนวนได้', 'error');
        return;
      }
      if (data.removed) {
        _qtyCommitted.delete(itemId);
        _queuedQty.delete(itemId);
        const card = document.getElementById(`item-${itemId}`);
        if (card) card.remove();
        removeSummaryItem(itemId);
        checkCartEmpty();
      } else {
        _qtyCommitted.set(itemId, data.quantity);
        setQtyDisplay(itemId, data.quantity);
        const subtotal = document.getElementById(`subtotal-${itemId}`);
        if (subtotal) subtotal.innerText = data.subtotal.toFixed(2);
        updateSummaryItem(itemId, data);
      }
      applyCartTotals(seq, data);
      if (typeof loadMiniCart === 'function') loadMiniCart();
    })
    .catch(cartErrorToast)
    .finally(function() {
      _pendingQtyItems.delete(itemId);
      setCartItemBusy(itemId, false);
    });
}

function removeItem(itemId) {
  if (_pendingQtyItems.has(itemId)) return;
  clearTimeout(_qtyTimers.get(itemId)); _qtyTimers.delete(itemId);
  _queuedQty.delete(itemId);
  _pendingQtyItems.add(itemId);
  setCartItemBusy(itemId, true);
  const seq = ++_cartUpdateSeq;
  apiPost(`/cart/remove-ajax/${itemId}/`)
    .then(cartJson)
    .then(function(data) {
      if (!data.success) {
        if (typeof showToast === 'function') showToast(data.error || 'ไม่สามารถลบสินค้าได้', 'error');
        return;
      }
      _qtyCommitted.delete(itemId);
      document.getElementById(`item-${itemId}`)?.remove();
      removeSummaryItem(itemId);
      checkCartEmpty();
      applyCartTotals(seq, data);
      if (typeof loadMiniCart === 'function') loadMiniCart();
      if (typeof showToast === 'function') showToast('ลบสินค้าออกจากตะกร้าแล้ว', 'success');
    })
    .catch(cartErrorToast)
    .finally(function() {
      _pendingQtyItems.delete(itemId);
      setCartItemBusy(itemId, false);
    });
}

function toggleBox(itemId) {
  const existingCard = document.getElementById(`item-${itemId}`);
  const existingCb = existingCard ? existingCard.querySelector('input[type="checkbox"]') : null;
  if (_pendingQtyItems.has(itemId)) {
    if (existingCb) existingCb.checked = !existingCb.checked;
    return;
  }
  _pendingQtyItems.add(itemId);
  _togglePending++;
  setCartItemBusy(itemId, true);
  const checkbox = existingCb;
  const seq = ++_cartUpdateSeq;
  apiPost(`/cart/toggle-box-ajax/${itemId}/`)
    .then(cartJson)
    .then(function(data) {
      if (!data.success) {
        if (checkbox) checkbox.checked = !checkbox.checked;
        if (typeof showToast === 'function') showToast(data.error || 'ไม่สามารถเปลี่ยนตัวเลือกกล่องได้', 'error');
        return;
      }
      const subtotal = document.getElementById(`subtotal-${itemId}`);
      if (subtotal) subtotal.innerText = Number(data.subtotal).toFixed(2);
      updateSummaryItem(itemId, data);
      applyCartTotals(seq, data);
      if (typeof refreshMiniCart === 'function') refreshMiniCart();
      if (typeof showToast === 'function') showToast(data.with_box ? '📦 รับกล่องแล้ว' : 'ไม่รับกล่องแล้ว', 'success');
    })
    .catch(function(err) {
      if (checkbox) checkbox.checked = !checkbox.checked;
      cartErrorToast(err);
    })
    .finally(function() {
      _togglePending = Math.max(0, _togglePending - 1);
      _pendingQtyItems.delete(itemId);
      setCartItemBusy(itemId, false);
    });
}

// ---------------- Qty control: manual entry + hold-to-repeat ----------------
const _qtyTimers = new Map();

function qtyEl(itemId) { return document.getElementById('qty-' + itemId); }

function currentQty(itemId) {
  const el = qtyEl(itemId);
  const v = el ? parseInt(el.value, 10) : 1;
  return isNaN(v) ? 1 : v;
}

function readMin(itemId) {
  const el = qtyEl(itemId);
  const m = el ? parseInt(el.getAttribute('data-min'), 10) : 1;
  return isNaN(m) || m < 1 ? 1 : m;
}


function readMax(itemId) { const el = qtyEl(itemId); const m = el ? parseInt(el.getAttribute('data-max'), 10) : 999; return isNaN(m) ? 999 : m; }

function updateQtyButtons(itemId) {
  const el = qtyEl(itemId); if (!el) return;
  const root = el.closest('.qty-selector-modern') || el.closest('.qty-group'); if (!root) return;
  const cur = currentQty(itemId), min = readMin(itemId), max = readMax(itemId);
  const dec = root.querySelector('[data-qty-dir="-1"]');
  const inc = root.querySelector('[data-qty-dir="1"]');
  if (dec) dec.disabled = cur <= min;
  if (inc) inc.disabled = cur >= max;
}

function qtyToast(msg) { if (typeof showToast === 'function') showToast(msg, 'error'); }

function setQtyDisplay(itemId, qty) {
  const el = qtyEl(itemId);
  if (el) el.value = qty;
  updateQtyButtons(itemId);
}

function scheduleSetQuantity(itemId, qty) {
  clearTimeout(_qtyTimers.get(itemId));
  _qtyTimers.set(itemId, setTimeout(function() { _qtyTimers.delete(itemId); setQuantity(itemId, qty); }, 120));
}

function setQuantity(itemId, rawQty) {
  const qty = parseInt(rawQty, 10);
  if (isNaN(qty)) { setQtyDisplay(itemId, currentQty(itemId)); return; }
  const min = readMin(itemId), max = readMax(itemId);
  const clamped = Math.min(max, Math.max(min, qty));
  if (_pendingQtyItems.has(itemId)) {
    // Keep only the latest requested value and send it when the current request ends.
    _queuedQty.set(itemId, clamped);
    return;
  }
  _pendingQtyItems.add(itemId);
  setCartItemBusy(itemId, true);
  const prevQty = _qtyCommitted.has(itemId) ? _qtyCommitted.get(itemId) : clamped;
  const seq = ++_cartUpdateSeq;
  apiPost('/cart/set-quantity-ajax/' + itemId + '/', { quantity: clamped })
    .then(cartJson)
    .then(function(data) {
      if (!data.success) {
        if (data.quantity != null) {
          _qtyCommitted.set(itemId, data.quantity);
          setQtyDisplay(itemId, data.quantity);
        } else {
          setQtyDisplay(itemId, prevQty);
        }
        if (typeof showToast === 'function') showToast(data.error || 'ไม่สามารถอัปเดตจำนวนได้', 'error');
        return;
      }
      _qtyCommitted.set(itemId, data.quantity);
      setQtyDisplay(itemId, data.quantity);
      const subtotal = document.getElementById('subtotal-' + itemId);
      if (subtotal) subtotal.innerText = Number(data.subtotal).toFixed(2);
      updateSummaryItem(itemId, data);
      applyCartTotals(seq, data);
      if (typeof loadMiniCart === 'function') loadMiniCart();
    })
    .catch(function(err) {
      // Network / server error: revert optimistic quantity to the last confirmed value.
      setQtyDisplay(itemId, prevQty);
      cartErrorToast(err);
    })
    .finally(function() {
      _pendingQtyItems.delete(itemId);
      setCartItemBusy(itemId, false);
      if (_queuedQty.has(itemId)) {
        const nextQty = _queuedQty.get(itemId);
        _queuedQty.delete(itemId);
        setQuantity(itemId, nextQty);
      }
    });
}

function stepQty(itemId, delta) {
  const cur = currentQty(itemId);
  const min = readMin(itemId);
  let next = cur + delta;
  if (delta < 0 && next < min) {
    // cannot go below minimum; at min=1 and cur=1, remove item
    if (min <= 1 && cur <= 1) {
      clearTimeout(_qtyTimers.get(itemId)); _qtyTimers.delete(itemId);
      removeItem(itemId);
      return;
    }
    next = min;
  }
  const max = readMax(itemId);
  if (next > max) { next = max; qtyToast('สูงสุด ' + max + ' ชิ้น'); }
  next = Math.min(max, Math.max(min, next));
  setQtyDisplay(itemId, next);
  scheduleSetQuantity(itemId, next);
}

function onQtyInput(itemId, el) {
  let v = parseInt(el.value, 10);
  if (isNaN(v)) return;            // wait until digits are entered
  const min = readMin(itemId), max = readMax(itemId);
  if (v < min) { v = min; el.value = min; qtyToast('ต่ำสุด ' + min + ' ชิ้น'); }
  if (v > max) { v = max; el.value = max; qtyToast('สูงสุด ' + max + ' ชิ้น'); }
  clearTimeout(_qtyTimers.get(itemId));
  _qtyTimers.set(itemId, setTimeout(function() { _qtyTimers.delete(itemId); setQuantity(itemId, v); }, 350));
}

function bindQtyHolds() {
  // manual input binding
  document.querySelectorAll('input.qty-input[data-item-id]').forEach(function(inp) {
    if (inp._qtyBound) return; inp._qtyBound = true;
    const itemId = parseInt(inp.getAttribute('data-item-id'), 10);
    const initQty = parseInt(inp.value, 10);
    if (!_qtyCommitted.has(itemId) && !isNaN(initQty)) _qtyCommitted.set(itemId, initQty);
    inp.addEventListener('change', function() { onQtyInput(itemId, inp); });
    inp.addEventListener('keydown', function(e) {
      if (e.key === 'Enter') { e.preventDefault(); onQtyInput(itemId, inp); inp.blur(); }
    });
    inp.addEventListener('input', function() {
      const clean = (inp.value || '').replace(/[^0-9]/g, '');
      if (clean !== inp.value) inp.value = clean;
    });
    updateQtyButtons(itemId);
  });

  // delegated +/- with hold-to-repeat (no per-button binding / cache issue)
  if (window._cartQtyDelegated) return; window._cartQtyDelegated = true;
  let delayT = null, repeatT = null, held = false, activeBtn = null;
  function clear() { clearTimeout(delayT); clearInterval(repeatT); delayT = null; repeatT = null; }
  function start(btn, e) {
    if (!btn || btn.disabled) return;
    if (e) e.preventDefault();
    activeBtn = btn; held = false;
    const itemId = parseInt(btn.getAttribute('data-qty-item'), 10);
    const dir = parseInt(btn.getAttribute('data-qty-dir'), 10);
    delayT = setTimeout(function() {
      held = true; stepQty(itemId, dir);
      repeatT = setInterval(function() { stepQty(itemId, dir); }, 150);
    }, 320);
  }
  function end() {
    const btn = activeBtn; const wasHeld = held; clear();
    if (btn && !wasHeld) { const itemId = parseInt(btn.getAttribute('data-qty-item'), 10); const dir = parseInt(btn.getAttribute('data-qty-dir'), 10); stepQty(itemId, dir); }
    activeBtn = null;
  }
  document.addEventListener('mousedown', function(e) { const b = e.target.closest('[data-qty-dir][data-qty-item]'); if (b) start(b, e); });
  document.addEventListener('mouseup', end);
  document.addEventListener('mouseleave', clear);
  document.addEventListener('mouseout', function(e) { if (e.target.closest && e.target.closest('[data-qty-dir][data-qty-item]')) clear(); });
  document.addEventListener('touchstart', function(e) { const b = e.target.closest('[data-qty-dir][data-qty-item]'); if (b) start(b, e); }, { passive: false });
  document.addEventListener('touchend', function(e) { if (activeBtn) e.preventDefault(); end(); }, { passive: false });
  document.addEventListener('touchcancel', function() { clear(); activeBtn = null; });
  document.addEventListener('click', function(e) { if (e.target.closest && e.target.closest('[data-qty-dir][data-qty-item]')) e.preventDefault(); }, true);
}

document.addEventListener('DOMContentLoaded', bindQtyHolds);
