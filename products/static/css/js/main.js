function getCSRFToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  if (meta) return meta.getAttribute('content');
  const cookie = document.cookie.split('; ').find(r => r.startsWith('csrftoken='));
  return cookie ? cookie.split('=')[1] : '';
}

function _fbEscape(text) {
  return String(text == null ? '' : text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function showToast(message, type) {
  type = type || 'success';
  const toastElement = document.getElementById("cartToast");
  if (!toastElement) return;
  const body = toastElement.querySelector(".toast-body");
  if (body) body.innerText = message;
  toastElement.className = 'toast align-items-center toast-custom border-0';
  const colorClass = {
    error: 'text-bg-danger',
    warning: 'text-bg-warning',
    info: 'text-bg-info',
    success: 'text-bg-success',
  }[type] || 'text-bg-success';
  toastElement.classList.add(colorClass);
  if (typeof bootstrap === 'undefined' || !bootstrap.Toast) {
    // CDN โหลดไม่ได้: อย่างน้อยให้ผู้ใช้ยังเห็นข้อความแจ้งเตือน
    window.alert(message);
    return;
  }
  const toast = bootstrap.Toast.getOrCreateInstance(toastElement);
  toast.show();
}

// ---------------- Shared button loading / success / error states ----------------
// ฟังก์ชันกลางสำหรับแสดงสถานะ "กำลังส่ง" บนปุ่ม:
// - ไม่ใช้ disabled attribute เพื่อไม่ให้ค่า name/value ของปุ่ม submit หายไปจากฟอร์ม
// - ใช้ pointer-events:none + class is-loading กันคลิกซ้ำ และเก็บ HTML เดิมไว้คืนค่า
function setButtonLoading(btn, loadingText) {
  if (!btn) return;
  if (!btn.__fbLoading) {
    if (btn.tagName === 'INPUT') {
      btn.__fbOrigValue = btn.value;
    } else {
      btn.__fbOrigHtml = btn.innerHTML;
    }
    btn.__fbLoading = true;
  }
  var text = loadingText;
  if (typeof text === 'undefined' || text === null) {
    if (btn.hasAttribute('data-loading-text')) {
      text = btn.getAttribute('data-loading-text');
    } else {
      var plain = (btn.textContent || '').replace(/\s+/g, ' ').trim();
      text = plain.length > 2 ? 'กำลังดำเนินการ...' : '';
    }
  }
  if (btn.tagName === 'INPUT') {
    btn.value = text || 'กำลังส่ง...';
  } else {
    var html = '<span class="btn-spinner" aria-hidden="true"></span>';
    if (text) html += '<span class="btn-loading-text">' + _fbEscape(text) + '</span>';
    btn.innerHTML = html;
  }
  btn.classList.add('is-loading');
  btn.setAttribute('aria-busy', 'true');
  btn.setAttribute('aria-disabled', 'true');
}

function setButtonIdle(btn) {
  if (!btn || !btn.__fbLoading) return;
  if (btn.tagName === 'INPUT') {
    btn.value = btn.__fbOrigValue || '';
  } else {
    btn.innerHTML = btn.__fbOrigHtml || '';
  }
  btn.classList.remove('is-loading');
  btn.removeAttribute('aria-busy');
  btn.removeAttribute('aria-disabled');
  btn.__fbLoading = false;
  delete btn.__fbOrigHtml;
  delete btn.__fbOrigValue;
}

// รองรับงาน async ที่อาจมีหลายคำขอซ้อนกันบนปุ่มเดียว (เช่น แชทที่ส่งต่อเนื่องได้)
function beginButtonLoading(btn, loadingText) {
  if (!btn) return function () {};
  btn.__fbBusyCount = (btn.__fbBusyCount || 0) + 1;
  if (btn.__fbBusyCount === 1) setButtonLoading(btn, loadingText);
  var ended = false;
  return function endButtonLoading() {
    if (ended) return;
    ended = true;
    btn.__fbBusyCount = Math.max(0, (btn.__fbBusyCount || 1) - 1);
    if (btn.__fbBusyCount === 0) setButtonIdle(btn);
  };
}

function resetAllLoadingStates() {
  document.querySelectorAll('.is-loading').forEach(function (el) {
    if (el.__fbLoading) {
      el.__fbBusyCount = 0;
      setButtonIdle(el);
    } else {
      el.classList.remove('is-loading');
      el.removeAttribute('aria-busy');
      el.removeAttribute('aria-disabled');
    }
  });
  document.querySelectorAll('.is-updating').forEach(function (el) {
    el.classList.remove('is-updating');
    el.removeAttribute('aria-busy');
  });
  document.querySelectorAll('form[data-fb-submitting="1"]').forEach(function (form) {
    delete form.dataset.fbSubmitting;
  });
  try {
    if (typeof _pendingQtyItems !== 'undefined' && _pendingQtyItems.clear) _pendingQtyItems.clear();
    if (typeof _queuedQty !== 'undefined' && _queuedQty.clear) _queuedQty.clear();
    if (typeof _togglePending !== 'undefined') _togglePending = 0;
  } catch (e) {}
  window.__checkoutSubmitting = false;
  window.__slipSubmitting = false;
}

window.addEventListener('pageshow', resetAllLoadingStates);

// ฟอร์ม POST ทุกฟอร์ม (รวมฟอร์มในหลังบ้าน/บัญชี) แสดง loading + กันส่งซ้ำอัตโนมัติ
// ฟอร์มที่มี onsubmit confirm(): ถ้าผู้ใช้กด Cancel จะมี defaultPrevented จึงไม่แสดง loading
document.addEventListener('submit', function (e) {
  var form = e.target;
  if (!form || !form.matches || !form.matches('form')) return;
  if (e.defaultPrevented) return;
  if ((form.getAttribute('method') || 'get').toLowerCase() !== 'post') return;
  if (form.hasAttribute('data-no-loading')) return;

  if (form.dataset.fbSubmitting === '1') {
    e.preventDefault();
    showToast('กำลังดำเนินการ กรุณารอสักครู่...', 'info');
    return;
  }
  form.dataset.fbSubmitting = '1';

  var btn = e.submitter || form.querySelector('button[type="submit"], input[type="submit"], button:not([type])');
  if (btn) {
    var loadingText;
    if (btn.hasAttribute('data-loading-text')) loadingText = btn.getAttribute('data-loading-text');
    else if (btn.tagName === 'INPUT') loadingText = 'กำลังดำเนินการ...';
    setButtonLoading(btn, loadingText);
  }
}, false);

function copyTracking() {
  const el = document.getElementById("tracking-text");
  if (!el) return;
  navigator.clipboard.writeText(el.textContent.trim()).then(() => {
    showToast("คัดลอกเลขแทร็กแล้ว ✅");
  }).catch(() => {
    const range = document.createRange();
    range.selectNode(el);
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    document.execCommand("copy");
    window.getSelection().removeAllRanges();
    showToast("คัดลอกเลขแทร็กแล้ว ✅");
  });
}

function addToCart(productId, qty, withBox, btn) {
  if (btn && btn.__fbLoading) return;
  qty = qty || 1;
  var params = { qty: qty };
  if (withBox) params.with_box = '1';
  if (btn) {
    var loadingText = btn.classList.contains('ap-add') ? '' : 'กำลังเพิ่ม...';
    setButtonLoading(btn, loadingText);
  }
  fetch('/add-to-cart-ajax/' + productId + '/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
      'X-CSRFToken': getCSRFToken(),
    },
    body: new URLSearchParams(params),
  })
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = '/accounts/login/?next=' + window.location.pathname;
        return null;
      }
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok && data && !data.error) data.error = 'ไม่สามารถเพิ่มสินค้าได้';
        return data;
      });
    })
    .then(function (data) {
      if (data === null) return; // กำลังพาไปหน้า login
      if (!data || !data.success) {
        if (btn) setButtonIdle(btn);
        showToast((data && data.error) || 'ไม่สามารถเพิ่มสินค้าได้', 'error');
        return;
      }
      updateCartCount(data.cart_count);
      if (typeof refreshMiniCart === 'function') refreshMiniCart();
      if (btn) setButtonIdle(btn);
      showToast('✅ เพิ่มสินค้าลงตะกร้าแล้ว');
    })
    .catch(function () {
      if (btn) setButtonIdle(btn);
      showToast('เกิดข้อผิดพลาด กรุณาลองใหม่', 'error');
    });
}

// ---------------- Product-page quantity (+/-, hold, manual, 1..999) ----------------
function pqGet(id){var el=document.getElementById('pq-input-'+id);if(!el)return 1;var min=parseInt(el.dataset.pqMin||el.min,10)||1;var v=parseInt(el.value,10);if(isNaN(v))v=min;return Math.max(min,Math.min(999,v));}
function pqAdjust(id,dir){var el=document.getElementById('pq-input-'+id);if(!el)return;var min=parseInt(el.dataset.pqMin||el.min,10)||1;var v=Math.max(min,Math.min(999,pqGet(id)+dir));el.value=v;_pqUpdate(id);}
function _pqUpdate(id){var el=document.getElementById('pq-input-'+id);if(!el)return;var min=parseInt(el.dataset.pqMin||el.min,10)||1,v=pqGet(id);var root=el.closest('.qty-selector-modern')||el.closest('.qty-group');if(!root)return;var d=root.querySelector('[data-pq-dir="-1"]'),i=root.querySelector('[data-pq-dir="1"]');if(d)d.disabled=v<=min;if(i)i.disabled=v>=999;}

var _pqDelay=null,_pqRepeat=null,_pqHeld=false,_pqBtn=null;
function _pqClear(){clearTimeout(_pqDelay);clearInterval(_pqRepeat);_pqDelay=null;_pqRepeat=null;}
function _pqStart(btn,e){ if(!btn||btn.disabled)return; if(e)e.preventDefault(); _pqBtn=btn; _pqHeld=false;
  var id=btn.getAttribute('data-pq-item'); var dir=parseInt(btn.getAttribute('data-pq-dir'),10);
  _pqDelay=setTimeout(function(){_pqHeld=true;pqAdjust(id,dir);_pqRepeat=setInterval(function(){pqAdjust(id,dir);},150);},320); }
function _pqEnd(){ var b=_pqBtn; _pqClear(); if(b&&!_pqHeld){ var id=b.getAttribute('data-pq-item'); var dir=parseInt(b.getAttribute('data-pq-dir'),10); pqAdjust(id,dir); } _pqBtn=null; }

document.addEventListener('mousedown',function(e){ var b=e.target.closest('.pq-btn'); if(b)_pqStart(b,e); });
document.addEventListener('mouseup',function(){ _pqEnd(); });
document.addEventListener('mouseleave',function(){ _pqClear(); });
document.addEventListener('mouseout',function(e){ if(e.target.closest('.pq-btn')) _pqClear(); });
document.addEventListener('touchstart',function(e){ var b=e.target.closest('.pq-btn'); if(b)_pqStart(b,e); },{passive:false});
document.addEventListener('touchend',function(e){ if(_pqBtn){e.preventDefault();} _pqEnd(); },{passive:false});
document.addEventListener('touchcancel',function(){ _pqClear(); _pqBtn=null; });
document.addEventListener('click',function(e){ if(e.target.closest('.pq-btn')) e.preventDefault(); },true);
document.addEventListener('input',function(e){ if(e.target.classList&&e.target.classList.contains('pq-input')){ var c=(e.target.value||'').replace(/[^0-9]/g,''); if(c!==e.target.value)e.target.value=c; } });
document.addEventListener('change',function(e){ if(e.target.classList&&e.target.classList.contains('pq-input')){ var id=e.target.id.replace('pq-input-',''); var min=parseInt(e.target.dataset.pqMin||e.target.min,10)||1; var v=parseInt(e.target.value,10); if(isNaN(v))v=min; v=Math.max(min,Math.min(999,v)); e.target.value=v; _pqUpdate(id); } });
function _pqInit(){ document.querySelectorAll('.pq-input').forEach(function(inp){ var id=inp.id.replace('pq-input-',''); _pqUpdate(id); }); }
document.addEventListener('DOMContentLoaded',_pqInit);
if(document.readyState!=='loading') _pqInit();

// ---------------- Password show / hide ----------------
// ทุกช่องรหัสผ่าน (login / register / reset / change / admin) มีปุ่มรูปตาให้แตะดูรหัสของตัวเอง
// ทำงานอัตโนมัติกับ input[type=password] ทุกตัว ไม่ต้องแก้ทีละฟอร์ม
(function () {
  function enhancePasswordInput(input) {
    if (!input || input.dataset.fbPasswordToggle === '1') return;
    var parent = input.parentNode;
    if (!parent) return;
    input.dataset.fbPasswordToggle = '1';

    var wrap = document.createElement('div');
    wrap.className = 'password-field';
    parent.insertBefore(wrap, input);
    wrap.appendChild(input);

    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'password-toggle-btn';
    btn.setAttribute('aria-label', 'แสดงรหัสผ่าน');
    btn.setAttribute('aria-pressed', 'false');
    btn.setAttribute('title', 'แสดงรหัสผ่าน');
    btn.innerHTML = '<i class="bi bi-eye" aria-hidden="true"></i>';
    wrap.appendChild(btn);

    function setVisible(visible) {
      input.type = visible ? 'text' : 'password';
      btn.setAttribute('aria-pressed', visible ? 'true' : 'false');
      btn.setAttribute('aria-label', visible ? 'ซ่อนรหัสผ่าน' : 'แสดงรหัสผ่าน');
      btn.setAttribute('title', visible ? 'ซ่อนรหัสผ่าน' : 'แสดงรหัสผ่าน');
      btn.innerHTML = '<i class="bi ' + (visible ? 'bi-eye-slash' : 'bi-eye') + '" aria-hidden="true"></i>';
    }

    // ไม่ให้ปุ่มแย่ง focus จากช่องรหัสผ่าน (บนมือถือคีย์บอร์ดจะไม่หลุด)
    btn.addEventListener('pointerdown', function (e) { e.preventDefault(); });
    btn.addEventListener('mousedown', function (e) { e.preventDefault(); });
    btn.addEventListener('click', function () {
      var willShow = input.type === 'password';
      setVisible(willShow);
      try { input.focus({ preventScroll: true }); } catch (e) { input.focus(); }
    });
  }

  function initPasswordToggles(root) {
    (root || document).querySelectorAll('input[type="password"]').forEach(enhancePasswordInput);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { initPasswordToggles(); });
  } else {
    initPasswordToggles();
  }
  window.initPasswordToggles = initPasswordToggles;
})();

// แจ้งเตือนชัดเจนเมื่อ browser บล็อกการส่งฟอร์มเพราะข้อมูลไม่ครบ/ไม่ถูกต้อง
// (ปกติ browser จะ chỉ focus ช่องแรก ซึ่งผู้ใช้บนมือถืออาจไม่เห็นว่าผิดตรงไหน)
document.addEventListener('invalid', function (e) {
  var form = e.target && e.target.form;
  if (!form || form.dataset.fbInvalidNotified === '1') return;
  form.dataset.fbInvalidNotified = '1';
  setTimeout(function () { delete form.dataset.fbInvalidNotified; }, 1800);
  if (typeof showToast === 'function') {
    showToast('กรุณาตรวจสอบข้อมูลที่จำเป็นให้ครบถ้วน', 'warning');
  }
}, true);
