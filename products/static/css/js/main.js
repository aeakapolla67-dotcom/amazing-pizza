function getCSRFToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  if (meta) return meta.getAttribute('content');
  const cookie = document.cookie.split('; ').find(r => r.startsWith('csrftoken='));
  return cookie ? cookie.split('=')[1] : '';
}

function showToast(message, type) {
  type = type || 'success';
  const toastElement = document.getElementById("cartToast");
  if (!toastElement) return;
  toastElement.querySelector(".toast-body").innerText = message;
  toastElement.className = 'toast align-items-center border-0';
  toastElement.classList.add(type === 'error' ? 'text-bg-danger' : 'text-bg-success');
  const toast = bootstrap.Toast.getOrCreateInstance(toastElement);
  toast.show();
}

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

function addToCart(productId, qty, withBox) {
  qty = qty || 1;
  var params = { qty: qty };
  if (withBox) params.with_box = '1';
  fetch('/add-to-cart-ajax/'+productId+'/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
      'X-CSRFToken': getCSRFToken(),
    },
    body: new URLSearchParams(params),
  })
  .then(function(response) {
    if (response.status === 401) {
      window.location.href = '/accounts/login/?next='+window.location.pathname;
      return;
    }
    return response.json();
  })
  .then(function(data) {
    if (!data || !data.success) {
      showToast((data && data.error) || 'ไม่สามารถเพิ่มสินค้าได้', 'error');
      return;
    }
    updateCartCount(data.cart_count);
    if (typeof refreshMiniCart === 'function') refreshMiniCart();
    showToast('✅ เพิ่มสินค้าลงตะกร้าแล้ว');
  })
  .catch(function() {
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
