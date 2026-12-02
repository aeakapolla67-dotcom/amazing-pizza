import json
import logging
import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

import requests

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

_client = None
# โมเดลมาจาก settings/.env — วัดจริง 3.1-flash-lite เร็ว/เสถียรกว่า (token แรก 1.4-2.2s)
_MODEL = getattr(settings, "GEMINI_CUSTOMER_MODEL", "") or "gemini-3.1-flash-lite"
_ADMIN_MODEL = getattr(settings, "GEMINI_ADMIN_MODEL", "") or "gemini-3.1-flash-lite"
_FALLBACK_MODEL = getattr(settings, "GEMINI_FALLBACK_MODEL", "") or "gemini-3.5-flash-lite"
_REASONING_EFFORT = getattr(settings, "GEMINI_REASONING_EFFORT", "minimal")


def _reasoning():
    """ส่ง reasoning_effort เฉพาะเมื่อตั้งค่าไว้ (เว้นว่างใน .env = ไม่ส่ง)"""
    return {"reasoning_effort": _REASONING_EFFORT} if _REASONING_EFFORT else {}


def _model_unavailable(err):
    """429/quota กับ 404/503/not-found แยกกัน: อันหลังต้องเปลี่ยนชื่อโมเดล ไม่ใช่แค่เปลี่ยน key"""
    s = str(err).lower()
    return any(x in s for x in (
        "404", "not_found", "not found", "503", "high demand",
        "unavailable", "invalid model", "does not exist",
    ))


# กันโมเดลที่กำลัง 503 ถูกยิงซ้ำทุกข้อความ (Gemini free tier มีช่วง high demand)
_MODEL_COOLDOWN_SECONDS = 300


def _model_cooldown_key(model):
    return f"ai:model_down:{model}"


def _model_in_cooldown(model):
    return bool(cache.get(_model_cooldown_key(model)))


def _mark_model_down(model, err):
    if _model_unavailable(err):
        cache.set(_model_cooldown_key(model), str(err)[:200], _MODEL_COOLDOWN_SECONDS)
        logger.warning("Model %s marked unavailable for %ss: %s", model, _MODEL_COOLDOWN_SECONDS, str(err)[:120])


def _candidate_pairs(primary_model, primary_key, secondary_key, fallback_model):
    """ลำดับ (model, key) ที่จะลอง — key อื่นก่อน (กรณี 429) แล้วค่อยเปลี่ยนโมเดล (กรณี 503)"""
    pairs = []
    seen = set()

    def add(model, key):
        if not key or not model or (model, key) in seen:
            return
        seen.add((model, key))
        pairs.append((model, key))

    add(primary_model, primary_key)
    if secondary_key and secondary_key != primary_key:
        add(primary_model, secondary_key)
    if fallback_model and fallback_model != primary_model:
        add(fallback_model, primary_key)
        add(fallback_model, secondary_key)

    if _model_in_cooldown(primary_model) and fallback_model and fallback_model != primary_model:
        pairs.sort(key=lambda pair: pair[0] != fallback_model)
    return pairs

_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
)
_CONNECT_TIMEOUT = 10
_READ_TIMEOUT = 60  # was 100 — requests' own read timeout; kept as a first line of defense, but
                    # see _stream_post: measured live that Gemini can go quiet longer than this
                    # without requests ever raising (something on their end resets the socket's
                    # idle timer), so streaming calls no longer rely on this alone.
_HARD_DEADLINE = 100  # was 120 — total seconds before giving up on a (non-streamed) request.
                      # Measured live: a healthy reply's first token can legitimately take ~85-90s
                      # under current free-tier load, so this must stay above that or we'd cut off
                      # replies that were about to succeed.
_STREAM_NEXT_TIMEOUT = 20  # wall-clock cap on the gap BETWEEN chunks once a reply has started
                           # streaming — measured live at ~0.2-0.7s when healthy, so 20s is already
                           # generous slack, not a tight bound.
_DEFAULT_MAX_TOKENS = 300  # reverted a 300->220 "for speed" cut — measured live that a 1-token
                           # reply ("OK") still took ~82s end to end, same as everything else, so
                           # max_tokens has ~zero effect on the actual bottleneck (it's all upfront
                           # "thinking" time before generation starts, not generation throughput).
                           # A smaller budget only adds risk of the known failure mode where
                           # reasoning eats the whole budget and the visible answer comes back
                           # empty — no speed upside to justify that risk.


class _Message:
    def __init__(self, data):
        self.content = data.get("content") or ""


class _Choice:
    def __init__(self, data):
        self.message = _Message(data)


class _Response:
    def __init__(self, data):
        choices = data.get("choices") or [{}]
        self.choices = [_Choice(choices[0].get("message", {}))]


def _post(payload, api_key):
    def _do():
        return requests.post(
            _API_URL,
            json=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=(_CONNECT_TIMEOUT, _READ_TIMEOUT),
        )

    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(_do)
        resp = future.result(timeout=_HARD_DEADLINE)
    except FutureTimeout:
        future.cancel()
        raise RuntimeError(f"AI API timeout after {_HARD_DEADLINE}s")
    finally:
        executor.shutdown(wait=False)

    if resp.status_code != 200:
        raise RuntimeError(f"AI API error {resp.status_code}: {resp.text[:200]}")
    return _Response(resp.json())


class _Completions:
    def create(self, model=None, messages=None, temperature=0.7, max_tokens=_DEFAULT_MAX_TOKENS, **kwargs):
        payload = {
            "model": model or _MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            # thinking model: cap reasoning so max_tokens goes to the visible reply
            **_reasoning(),
        }
        return _post(payload, settings.GEMINI_API_KEY)


class _Chat:
    completions = _Completions()


class _Client:
    chat = _Chat()


def get_client():
    global _client
    if _client is None:
        key = settings.GEMINI_API_KEY
        if not key:
            logger.warning("GEMINI_API_KEY not configured")
            return None
        _client = _Client()
    return _client


def _iter_sse_text(resp):
    """แกะ SSE stream ('data: {...json...}') ให้เหลือแต่ข้อความ (delta.content) ทีละชิ้น

    ต้อง decode UTF-8 เองจาก bytes — หาใช้ iter_lines(decode_unicode=True) แล้ว
    requests จะใช้ resp.encoding (SSE ของ Gemini ไม่ระบุ charset → requests เดาว่า
    ISO-8859-1) ทำให้ภาษาไทยเพี้ยนเป็น "à¸ªà¸§..." ทันทีที่ถึงฝั่งเรา
    """
    for raw_line in resp.iter_lines():
        if isinstance(raw_line, bytes):
            raw_line = raw_line.decode("utf-8", "replace")
        if not raw_line or not raw_line.startswith("data:"):
            continue
        data = raw_line[len("data:"):].strip()
        if data == "[DONE]":
            return
        try:
            obj = json.loads(data)
        except json.JSONDecodeError:
            continue
        choices = obj.get("choices") or []
        if not choices:
            continue
        text = (choices[0].get("delta") or {}).get("content")
        if text:
            yield text


_STREAM_DONE = object()


def _run_stream_request(payload, api_key, q):
    """รันใน background thread: ยิง request จริง + วนอ่าน SSE ทั้งหมด แล้วส่งผลลัพธ์
    (ข้อความทีละชิ้น หรือ exception) เข้า queue ให้ตัว consumer (_stream_post) อ่าน —
    ทำแบบนี้เพื่อให้ consumer คุมเวลารอได้ด้วย wall-clock จริงผ่าน queue.get(timeout=...)
    ไม่ว่า thread นี้จะไปค้างอยู่ตรงไหนก็ตาม (ดูเหตุผลที่ _STREAM_NEXT_TIMEOUT/_HARD_DEADLINE)
    """
    resp = None
    try:
        resp = requests.post(
            _API_URL,
            json=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=(_CONNECT_TIMEOUT, _READ_TIMEOUT),
            stream=True,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"AI API error {resp.status_code}: {resp.text[:200]}")
        for text in _iter_sse_text(resp):
            q.put((True, text))
    except Exception as e:
        q.put((False, e))
    finally:
        if resp is not None:
            resp.close()
        q.put((True, _STREAM_DONE))


def _stream_post(payload, api_key):
    """ยิง request แบบ stream ใน background thread แล้ว yield ข้อความออกมาทีละชิ้น โดย
    จำกัดเวลารอ "ต่อชิ้น" ด้วย wall-clock จริงในเธรดหลัก (ไม่พึ่ง requests' read timeout
    อย่างเดียว) — เจอเคสจริงว่า Gemini เงียบได้นานเกิน read timeout ที่ตั้งไว้โดยไม่ throw
    เลย (เดาว่าฝั่งเขาส่ง keep-alive frame มา reset ตัวจับเวลาเรื่อยๆ ระหว่าง "คิด") ถ้าไม่มี
    ตัวคุมนี้ request ที่ค้างจริงๆ จะรอได้ไม่จำกัดเวลา

    สำคัญ: ต้องส่ง `"stream": true` ใน payload ด้วย — `requests.post(stream=True)`
    เป็นคนละเรื่อง (เป็นแค่บอก requests ให้ไม่โหลด response ทั้งก้อน) ถ้าไม่ส่ง
    Gemini จะตอบ JSON ปกติ แล้ว _iter_sse_text จะอ่าน chunk ไม่ได้เลย
    """
    stream_payload = dict(payload, stream=True)
    q = queue.Queue()
    threading.Thread(target=_run_stream_request, args=(stream_payload, api_key, q), daemon=True).start()

    deadline = _HARD_DEADLINE  # ใจกว้างสำหรับ token แรก (thinking model คิดนานได้ถึง ~85-90s)
    while True:
        try:
            ok, item = q.get(timeout=deadline)
        except queue.Empty:
            raise RuntimeError(f"AI stream stalled for over {deadline}s with no response")
        if not ok:
            raise item
        if item is _STREAM_DONE:
            return
        yield item
        deadline = _STREAM_NEXT_TIMEOUT  # เริ่มไหลแล้ว ช่องว่างระหว่าง chunk ควรสั้นมาก


_EMPTY_RETRY_MULTIPLIER = 3  # thinking model can burn the *entire* max_tokens budget on
                             # reasoning and yield zero visible tokens (see _DEFAULT_MAX_TOKENS
                             # comment above) — on that specific failure (200 OK, no chunks,
                             # no exception) retry once with a much bigger budget so the reply
                             # has room to land after reasoning. Only pays this cost on the
                             # rare empty case, not on every request.


def _stream_with_empty_retry(payload, api_key):
    got_any = False
    for chunk in _stream_post(payload, api_key):
        got_any = True
        yield chunk
    if not got_any:
        retry_payload = dict(payload, max_tokens=payload["max_tokens"] * _EMPTY_RETRY_MULTIPLIER)
        logger.warning(
            "Empty completion from %s (max_tokens=%d), retrying once with max_tokens=%d",
            payload.get("model"), payload["max_tokens"], retry_payload["max_tokens"],
        )
        yield from _stream_post(retry_payload, api_key)


def _stream_from_candidates(payload, pairs):
    """ลองทีละ (model, key) จนกว่าจะได้คำตอบ — retry ได้เฉพาะตอนยังไม่มี chunk ออกไป
    (ถ้า stream ไปแล้วค่อย error ห้ามลองใหม่เดี๋ยวข้อความซ้อน/ขาด)"""
    last_error = None
    for model, api_key in pairs:
        attempt = dict(payload, model=model)
        emitted = False
        try:
            for chunk in _stream_with_empty_retry(attempt, api_key):
                emitted = True
                yield chunk
            return
        except RuntimeError as exc:
            last_error = exc
            if emitted:
                raise
            _mark_model_down(model, exc)
            logger.warning(
                "AI attempt model=%s failed before output: %s", model, str(exc)[:160]
            )
    raise last_error or RuntimeError("ไม่มี Gemini model/key ที่ใช้งานได้")


def _completion_from_candidates(payload, pairs):
    """แบบไม่ stream (ใช้วิเคราะห์รีวิว) — ลอง (model, key) ตามลำดับเดียวกัน"""
    last_error = None
    for model, api_key in pairs:
        try:
            return _post(dict(payload, model=model), api_key)
        except RuntimeError as exc:
            last_error = exc
            _mark_model_down(model, exc)
            logger.warning(
                "AI completion model=%s failed: %s", model, str(exc)[:160]
            )
    raise last_error or RuntimeError("ไม่มี Gemini model/key ที่ใช้งานได้")


def stream_customer_completion(**kwargs):
    """แชทลูกค้า — ใช้ key หลักก่อน, ถ้า key หลักติด 429/quota ยืม key แอดมิน,
    ถ้าโมเดลหลักติด 503/high demand ให้เปลี่ยนไปโมเดลสำรอง (_FALLBACK_MODEL) อัตโนมัติ
    และจำโมเดลที่พังไว้ 5 นาทีเพื่อไม่ให้ทุกข้อความเสียเวลาลองของเดิมซ้ำ"""
    payload = {
        "model": kwargs.get("model") or _MODEL,
        "messages": kwargs["messages"],
        "temperature": kwargs.get("temperature", 0.7),
        "max_tokens": kwargs.get("max_tokens", _DEFAULT_MAX_TOKENS),
        **_reasoning(),
    }
    primary_key = settings.GEMINI_API_KEY
    admin_key = getattr(settings, "GEMINI_ADMIN_API_KEY", "")
    pairs = _candidate_pairs(payload["model"], primary_key, admin_key, _FALLBACK_MODEL)
    yield from _stream_from_candidates(payload, pairs)


def create_admin_completion(**kwargs):
    """วิเคราะห์รีวิว (ไม่ stream) — key แอดมินก่อน แล้วค่อย key หลัก/โมเดลสำรอง"""
    payload = {
        "model": kwargs.get("model") or _ADMIN_MODEL,
        "messages": kwargs["messages"],
        "temperature": kwargs.get("temperature", 0.7),
        "max_tokens": kwargs.get("max_tokens", _DEFAULT_MAX_TOKENS),
        **_reasoning(),
    }
    admin_key = getattr(settings, "GEMINI_ADMIN_API_KEY", "") or settings.GEMINI_API_KEY
    customer_key = settings.GEMINI_API_KEY
    pairs = _candidate_pairs(payload["model"], admin_key, customer_key, _FALLBACK_MODEL)
    return _completion_from_candidates(payload, pairs)


def stream_admin_completion(**kwargs):
    """แชทแอดมิน — เหมือน stream_customer_completion แต่สำคัญ key แอดมินก่อน"""
    payload = {
        "model": kwargs.get("model") or _ADMIN_MODEL,
        "messages": kwargs["messages"],
        "temperature": kwargs.get("temperature", 0.7),
        "max_tokens": kwargs.get("max_tokens", _DEFAULT_MAX_TOKENS),
        **_reasoning(),
    }
    admin_key = getattr(settings, "GEMINI_ADMIN_API_KEY", "") or settings.GEMINI_API_KEY
    customer_key = settings.GEMINI_API_KEY
    pairs = _candidate_pairs(payload["model"], admin_key, customer_key, _FALLBACK_MODEL)
    yield from _stream_from_candidates(payload, pairs)
