import time
from functools import wraps

from django.core.cache import cache
from django.http import HttpResponse, JsonResponse


def _default_key(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def rate_limit(key_prefix: str, max_requests: int = 5, window: int = 60, min_interval: float = 0, key_func=None, json_response: bool = False):
    """Rate limiter อย่างง่าย ใช้ Django cache

    - max_requests/window: จำกัดจำนวนครั้งรวมในช่วงเวลา (เหมือนเดิม)
    - min_interval: ระยะห่างขั้นต่ำระหว่างการยิง 2 ครั้งติดกัน (วินาที) — ใช้ดัก
      การยิงถี่เกินความเร็วที่มนุษย์พิมพ์ได้จริง (bot/script) แยกจาก max_requests
      เพราะคนพิมพ์เร็วมากๆ ยังผ่าน max_requests ได้ถ้าไม่ถี่ระดับ bot
    - key_func: ฟังก์ชันรับ request คืนค่า identity ที่จะใช้แยก rate limit
      (default = IP) — ควรใช้ user id แทน IP กับ endpoint ที่บังคับ login แล้ว
      เพราะหลายคนอาจใช้ IP เดียวกัน (wifi มหาลัย/ออฟฟิศ)
    - json_response: True = ตอบ 429 เป็น JSON (ไว้ใช้กับ endpoint ที่ frontend
      เรียก fetch().then(r => r.json()) เช่น AI chat)
    """
    def decorator(view):
        @wraps(view)
        def _wrapped(request, *args, **kwargs):
            identity = key_func(request) if key_func else _default_key(request)
            cache_key = f"rate_limit:{key_prefix}:{identity}"
            now = time.time()
            window_start = now - window

            history = cache.get(cache_key, [])
            history = [t for t in history if t > window_start]

            def _too_fast(message):
                if json_response:
                    return JsonResponse({"error": message}, status=429)
                return HttpResponse(message, status=429)

            if min_interval and history and (now - history[-1]) < min_interval:
                return _too_fast("กรุณารอสักครู่ก่อนส่งข้อความถัดไป")

            if len(history) >= max_requests:
                return _too_fast("คุณทำรายการเร็วเกินไป กรุณารอสักครู่แล้วลองใหม่")

            history.append(now)
            cache.set(cache_key, history, timeout=window)
            return view(request, *args, **kwargs)
        return _wrapped
    return decorator
