"""
Optional integration with SlipOK (https://slipok.com) — a Thai
slip-verification service that checks a payment slip against the *actual*
bank transaction ledger, not just what the image looks like. This is a
stronger signal than the local QR/OCR checks in ocr.py, which only read the
slip itself and can in principle be fooled by a well-made fake image.

Strictly opt-in: SLIPOK_API_KEY / SLIPOK_BRANCH_ID are blank by default, so
the project behaves exactly as before (free, no signup needed) unless
someone deliberately sets them in .env. SlipOK's free "OK BASIC" plan
covers 100 checks/month at no cost — plenty for a shop this size — so
turning this on doesn't require spending anything either, as long as usage
stays under that.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

_API_URL = "https://api.slipok.com/api/line/apikey/{branch_id}"
# A real HTTP call to a third party — keep it short so an unreachable/slow
# SlipOK doesn't stall the whole slip-check flow. The caller always has the
# free local checks to fall back to if this times out.
_TIMEOUT = 10


def is_configured() -> bool:
    return bool(getattr(settings, "SLIPOK_API_KEY", "") and getattr(settings, "SLIPOK_BRANCH_ID", ""))


def verify_with_slipok(image_path: str, expected_amount: float) -> dict | None:
    """
    ส่งไฟล์สลิปไปให้ SlipOK ตรวจ (log=true = ให้เช็คกับธนาคารจริง + กันสลิปซ้ำ
    ในฝั่งของ SlipOK เองด้วย) พร้อมยอดเงินที่คาดไว้ให้ช่วยตรวจให้เลย

    คืนค่า:
      - dict ที่มี "success": True  → SlipOK ยืนยันแล้วว่าสลิปจริง ยอดตรง
      - dict ที่มี "success": False → SlipOK เช็คแล้วไม่ผ่าน (ดู "message")
      - None → ไม่ได้ตั้งค่าไว้ หรือเรียก API ไม่สำเร็จ (network error/
        timeout/โควตาหมด) — ถือว่า "ยังไม่รู้ผล" ให้ caller ไปเช็คทางอื่นต่อ
        (fallback ฟรีที่ทำเองในเครื่อง) ไม่ใช่ปฏิเสธสลิปไปเลยเพราะ SlipOK
        เข้าไม่ถึงชั่วคราว
    """
    api_key = getattr(settings, "SLIPOK_API_KEY", "")
    branch_id = getattr(settings, "SLIPOK_BRANCH_ID", "")
    if not api_key or not branch_id:
        return None

    try:
        with open(image_path, "rb") as f:
            resp = requests.post(
                _API_URL.format(branch_id=branch_id),
                headers={"x-authorization": api_key},
                files={"files": f},
                data={"log": "true", "amount": str(expected_amount)},
                timeout=_TIMEOUT,
            )
    except (OSError, requests.RequestException) as e:
        logger.warning("SlipOK request failed: %s", e)
        return None

    if resp.status_code == 429:
        logger.warning("SlipOK quota exceeded (free tier is 100 checks/month)")
        return None

    try:
        data = resp.json()
    except ValueError:
        logger.warning("SlipOK returned a non-JSON response (status=%s)", resp.status_code)
        return None

    if "success" not in data:
        logger.warning("SlipOK response missing 'success' field: %s", data)
        return None

    return data
