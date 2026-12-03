import hashlib
import logging
import os
import re
from collections import Counter
from datetime import date, timedelta

import cv2
import numpy as np
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Order, PaymentVerification, SlipEvidence

logger = logging.getLogger(__name__)

_reader = None

# --- Configuration ---
PROMPTPAY_NUMBER = os.getenv("PROMPTPAY_NUMBER", "0834408596")
SHOP_NAME = os.getenv("SHOP_NAME", "")
# สลิปของร้านอาจพิมพ์ชื่อผู้รับเป็น "Amazing Pizza" หรือ "อเมซิ่ง พิซซ่า"
# (ชื่อเดิม "Amezing Pizza" ยังรับอยู่ใน SHOP_PAYEE_NAMES เผื่อสลิปที่พิมพ์ก่อนเปลี่ยนชื่อ)
# → รับทั้ง 3 แบบ กันไม่ให้เปลี่ยนชื่อร้านแล้วสลิปจริงตก REVIEW ทั้งหมด
SHOP_PAYEE_NAMES = [
    name.strip()
    for name in os.getenv("SHOP_PAYEE_NAMES", SHOP_NAME).split(",")
    if name.strip()
]
OCR_CONFIDENCE_MIN = 0.35

# สลิปที่วันที่อ่านได้ห่างจากตอนสร้างออเดอร์เกินช่วงนี้ ถือว่า "เก่าเกินไป"
# (STALE_TRANSACTION) — อนุญาตก่อนวันที่สร้างออเดอร์ได้นิดหน่อยเผื่อ
# timezone/นาฬิกาเครื่องคลาดเคลื่อน และหลังจากนั้นได้ไม่กี่วันเผื่อลูกค้าไม่
# ได้จ่ายทันที
STALE_BEFORE_DAYS = 1
STALE_AFTER_DAYS = 3

if PROMPTPAY_NUMBER.startswith("0066"):
    PROMPTPAY_ID = PROMPTPAY_NUMBER
elif PROMPTPAY_NUMBER.startswith("0") and len(PROMPTPAY_NUMBER) == 10:
    PROMPTPAY_ID = "0066" + PROMPTPAY_NUMBER[1:]
else:
    PROMPTPAY_ID = PROMPTPAY_NUMBER


def _get_reader():
    global _reader
    if _reader is None:
        try:
            import easyocr

            _reader = easyocr.Reader(["th", "en"], gpu=False, verbose=False)
            logger.info("EasyOCR reader loaded successfully")
        except Exception as e:
            logger.warning(f"EasyOCR not available: {e}")
            _reader = False
    return _reader if _reader is not False else None


# ── Image Preprocessing ──────────────────────────────────────────

def _load_image(image_path: str) -> tuple[np.ndarray | None, np.ndarray | None]:
    """
    Load image and return (original_bgr, preprocessed_gray).
    Returns (None, None) on failure.
    """
    try:
        original = cv2.imread(image_path)
        if original is None:
            return None, None

        gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)

        h, w = gray.shape
        if w > 2000:
            scale = 2000.0 / w
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        elif 0 < w < 500:
            scale = 800.0 / w
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

        denoised = cv2.fastNlMeansDenoising(gray, h=30)

        thresh = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )

        thresh = _deskew(thresh)

        kernel = np.ones((1, 1), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        return original, thresh
    except Exception as e:
        logger.warning(f"Image load/preprocess failed: {e}")
        return None, None


def _deskew(image: np.ndarray) -> np.ndarray:
    coords = np.column_stack(np.where(image > 0))
    if len(coords) < 10:
        return image
    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = 90 + angle
    if abs(angle) < 0.5:
        return image
    h, w = image.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        image, M, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE
    )


# ── QR Code Detection & Verification ─────────────────────────────

def _decode_qr(image: np.ndarray) -> list[str]:
    """Decode all QR codes from image. Tries multiple methods."""
    results = []
    detector = cv2.QRCodeDetector()

    data, bbox, _ = detector.detectAndDecode(image)
    if data:
        results.append(data)

    data2, _, _ = detector.detectAndDecode(cv2.bitwise_not(image))
    if data2 and data2 not in results:
        results.append(data2)

    return results


def _parse_emv_tlv(data: str) -> dict[str, str]:
    """Parse EMVCo QR TLV (2-digit tag + 2-digit len + value)."""
    result = {}
    i = 0
    while i + 4 <= len(data):
        try:
            tag = data[i:i+2]
            length = int(data[i+2:i+4])
            value = data[i+4:i+4+length]
            result[tag] = value
            i += 4 + length
        except (ValueError, IndexError):
            break
    return result


def _verify_qr_merchant(qr_data: str, expected_amount: float | None = None) -> tuple[bool, str]:
    """
    ตรวจสอบ QR payload PromptPay ว่าตรงกับร้านหรือไม่.
    คืนค่า (is_valid, reason)
      - (True, "ok") = QR ถูกต้อง
      - (False, "not_emv") = QR ไม่ใช่ PromptPay EMV เลย (ignore, neutral)
      - (False, "invalid_qr") = ขึ้นต้นแบบ EMV แต่โครงสร้างข้อมูลข้างในพัง
      - (False, "wrong_merchant") = QR เป็น PromptPay แต่คนละร้าน → REJECT
      - (False, "wrong_amount") = QR เป็น PromptPay แต่ยอดไม่ตรง → REJECT
    """
    if not qr_data.startswith("000201") and not qr_data.startswith("000211"):
        return False, "not_emv"

    try:
        tlv = _parse_emv_tlv(qr_data)

        merchant_raw = tlv.get("29", tlv.get("30", ""))
        if not merchant_raw:
            return False, "not_emv"

        sub = _parse_emv_tlv(merchant_raw)

        guid = sub.get("00", "")
        if guid != "A000000677010111":
            return False, "not_emv"

        pp_id = sub.get("01", sub.get("02", ""))
        if not pp_id:
            return False, "not_emv"

        if pp_id != PROMPTPAY_ID:
            logger.warning(f"QR PromptPay ID mismatch: expected={PROMPTPAY_ID}, got={pp_id}")
            return False, "wrong_merchant"

        if expected_amount is not None:
            amount_str = tlv.get("54", "")
            if amount_str:
                try:
                    qr_amt = float(amount_str)
                    if abs(qr_amt - expected_amount) > 1.0:
                        logger.warning(f"QR amount mismatch: expected={expected_amount}, got={qr_amt}")
                        return False, "wrong_amount"
                except ValueError:
                    pass

        return True, "ok"
    except Exception as e:
        logger.warning(f"QR payload parse error: {e}")
        return False, "invalid_qr"


# ── OCR with Confidence ──────────────────────────────────────────

def _ocr_text(image: np.ndarray) -> list[tuple[str, float]] | None:
    """
    OCR image array พร้อม confidence score.
    คืนค่า list[(text, confidence), ...] หรือ None

    ถ้าตั้ง OCR_SERVICE_URL (ไมโครเซอวิส) → ยิง HTTP ไป OCR service
    ไม่ตั้ง → ใช้ easyocr local (fallback, โหมด DB-only dev)
    ผลลัพธ์เหมือนกันทั้งสองเส้นทาง; ถ้าใช้ไม่ได้ → None (Fail Closed → REVIEW)
    """
    ocr_service_url = os.getenv("OCR_SERVICE_URL")
    if ocr_service_url:
        return _ocr_text_remote(image, ocr_service_url)

    reader = _get_reader()
    if reader is None:
        return None
    try:
        results = reader.readtext(image)
        return [(item[1], item[2]) for item in results]
    except Exception as e:
        logger.warning(f"OCR failed: {e}")
        return None


def _ocr_text_remote(image: np.ndarray, base_url: str) -> list[tuple[str, float]] | None:
    """ส่งรูปไป OCR microservice (POST /ocr multipart) → list[(text, confidence)]."""
    import requests

    try:
        ok, buf = cv2.imencode(".png", image)
        if not ok:
            logger.warning("OCR remote: cannot encode image to PNG")
            return None
        timeout = float(os.getenv("OCR_TIMEOUT", "120"))
        resp = requests.post(
            base_url.rstrip("/") + "/ocr",
            files={"image": ("slip.png", buf.tobytes(), "image/png")},
            timeout=timeout,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return [(str(t), float(c)) for t, c in results]
    except Exception as e:
        logger.warning(f"OCR remote failed: {e}")
        return None


def _filter_confidence(items: list[tuple[str, float]], threshold: float = OCR_CONFIDENCE_MIN) -> str:
    """กรอง text ตาม confidence threshold แล้วรวมเป็น string."""
    filtered = [t for t, conf in items if conf >= threshold]
    return " ".join(filtered)


# ── Slip Hash / Reuse ────────────────────────────────────────────

def _read_slip_bytes(image_path: str) -> bytes:
    with open(image_path, "rb") as f:
        return f.read()


def _slip_hash(image_path: str) -> str:
    return hashlib.sha256(_read_slip_bytes(image_path)).hexdigest()


def _is_reused_slip(image_path: str) -> bool:
    h = _slip_hash(image_path)
    return SlipEvidence.objects.filter(file_hash=h).exists()


# ── Amount Extraction & Cross-Validation ─────────────────────────

def _extract_amount(text: str) -> float | None:
    amounts = re.findall(r"[\d,]+\.\d{2}", text)
    nums = [
        float(a.replace(",", ""))
        for a in amounts
        if float(a.replace(",", "")) > 0
    ]
    return max(nums) if nums else None


def _cross_validate_amount(text: str) -> tuple[float | None, bool]:
    """
    Extract amount จากหลายตำแหน่งในสลิปและ cross-check.
    คืนค่า (amount, is_consistent)
    """
    amounts = re.findall(r"[\d,]+\.\d{2}", text)
    nums = [float(a.replace(",", "")) for a in amounts if float(a.replace(",", "")) > 0]
    if not nums:
        return None, True

    rounded = [round(n) for n in nums]
    counter = Counter(rounded)
    top_val, top_count = counter.most_common(1)[0]

    consistent = top_count >= len(nums) * 0.6
    max_amt = max(nums)
    return max_amt, consistent


# ── Bank Keywords / Bank Code ─────────────────────────────────────

def _has_bank_keywords(text: str) -> bool:
    keywords = [
        "พร้อมเพย์", "promptpay", "โอนเงิน", "transfer", "ธนาคาร",
        "kbank", "scb", "bbl", "กรุงไทย", "กรุงเทพ", "กสิกร",
        "ไทยพาณิชย์", "ทหารไทย", "ttb", "อยุธยา", "bay",
    ]
    t = text.lower()
    return any(kw in t for kw in keywords)


# แค่ระบุ "น่าจะเป็นธนาคารไหน" จากคำในรูป เพื่อใช้เป็นกุญแจกันใช้ซ้ำคู่กับ
# reference (ดู SlipEvidence.bank_code/reference) — ไม่ใช่แหล่งข้อมูลที่เชื่อ
# ถือเป็นหลักฐานอนุมัติ เพราะมาจาก OCR แก้ไขได้เหมือนกับยอดเงิน
_BANK_CODE_KEYWORDS = {
    "KBANK": ["kbank", "กสิกร"],
    "SCB": ["scb", "ไทยพาณิชย์"],
    "BBL": ["bbl", "กรุงเทพ"],
    "KTB": ["กรุงไทย", "ktb"],
    "TTB": ["ttb", "ทหารไทย", "ธนชาต"],
    "BAY": ["bay", "กรุงศรี", "อยุธยา"],
    "GSB": ["ออมสิน", "gsb"],
}


def _extract_bank_code(text: str) -> str:
    t = text.lower()
    for code, keywords in _BANK_CODE_KEYWORDS.items():
        if any(kw in t for kw in keywords):
            return code
    return ""


# ── Date Extraction & Consistency ────────────────────────────────

_MONTH_MAP = {
    "ม.ค.": 1, "ก.พ.": 2, "มี.ค.": 3, "เม.ย.": 4,
    "พ.ค.": 5, "มิ.ย.": 6, "ก.ค.": 7, "ส.ค.": 8,
    "ก.ย.": 9, "ต.ค.": 10, "พ.ย.": 11, "ธ.ค.": 12,
    "มกราคม": 1, "กุมภาพันธ์": 2, "มีนาคม": 3, "เมษายน": 4,
    "พฤษภาคม": 5, "มิถุนายน": 6, "กรกฎาคม": 7, "สิงหาคม": 8,
    "กันยายน": 9, "ตุลาคม": 10, "พฤศจิกายน": 11, "ธันวาคม": 12,
}

_DATE_PATTERNS = [
    r"(\d{1,2})[/\-]\s*(\d{1,2})[/\-]\s*(\d{2,4})",
    r"(\d{1,2})\s*(ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.|มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)\s*(\d{2,4})",
]


def _normalize_year(y: int) -> int:
    """สลิปไทยมักโชว์ปี พ.ศ. (เช่น 2569 หรือย่อ 69) แต่บางระบบโชว์ ค.ศ.
    (2026) ตรงๆ — แปลงให้เป็น ค.ศ. เต็มเสมอ เพื่อให้เทียบกับ
    timezone.localdate() (ซึ่งเป็น ค.ศ.) ได้ตรงกันจริงๆ ไม่ใช่แค่ผ่านๆ
    (ของเดิมไม่เคยลบ 543 เลย — วันที่ พ.ศ. ที่ถูกต้องจะเทียบแล้วดูเหมือนอยู่
    ในอนาคตอีก ~543 ปี ทำให้เช็ค "วันที่เก่าเกินไป" ไม่เคยทำงานจริงกับสลิปที่
    ลงปี พ.ศ. ตามปกติ)"""
    if y < 100:
        # ปีย่อ 2 หลัก (เช่น 69) — สลิปไทยแทบไม่ใช้ปี ค.ศ. ย่อ จึงตีความเป็น
        # พ.ศ. ย่อเสมอ
        y += 2500
    if y >= 2400:
        # ปี พ.ศ. เต็ม (เช่น 2569) — แปลงเป็น ค.ศ. โดยลบ 543
        y -= 543
    return y


def _extract_date(text: str) -> date | None:
    dates = _extract_all_dates(text)
    return dates[0] if dates else None


def _extract_all_dates(text: str) -> list[date]:
    """Extract ALL dates from text."""
    results = []
    for pat in _DATE_PATTERNS:
        for m in re.finditer(pat, text):
            try:
                if pat.startswith(r"(\d{1,2})[/\-]"):
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    results.append(date(_normalize_year(y), mo, d))
                else:
                    d, mo_str, y = int(m.group(1)), m.group(2), int(m.group(3))
                    mo = _MONTH_MAP.get(mo_str)
                    if mo is None:
                        continue
                    results.append(date(_normalize_year(y), mo, d))
            except (ValueError, IndexError):
                continue
    return results


def _check_date_consistency(dates: list[date]) -> bool:
    """วันที่ทุกตำแหน่งในสลิปควรตรงกัน."""
    if len(dates) <= 1:
        return True
    return all(d == dates[0] for d in dates)


def _is_within_transaction_window(slip_date: date, order_created_at) -> bool:
    """วันที่ในสลิปควรอยู่ใกล้ๆ ตอนสร้างออเดอร์ (ดู STALE_BEFORE_DAYS/
    STALE_AFTER_DAYS) — กันเอาสลิปจริงเก่าๆ ที่บังเอิญยอดตรงกันมาใช้ซ้ำ."""
    order_date = timezone.localtime(order_created_at).date()
    return (order_date - timedelta(days=STALE_BEFORE_DAYS)) <= slip_date <= (order_date + timedelta(days=STALE_AFTER_DAYS))


# ── Reference / Transaction ID Extraction ────────────────────────

_REFERENCE_PATTERNS = [
    r"ref(?:erence)?\s*(?:no|number|#)?\s*[:.]?\s*([a-z0-9]{6,})",
    r"transaction\s*(?:id|no|number|#)?\s*[:.]?\s*([a-z0-9]{6,})",
    r"trx\s*n(?:o|umber)?[:\s]*([a-z0-9]{6,})",
    r"เลขที่?(?:รายการ|transaction|อ้างอิง|transfer)[:\s]*([a-z0-9]{6,})",
    r"(?:ใบเสร็จ|slip|receipt)\s*(?:เลขที่|no|#)[:\s]*([a-z0-9]{6,})",
    r"terminal\s*id\s*([a-z0-9]{4,})",
    r"รหัสอ้างอิง[:\s]*([a-z0-9]{6,})",
]


def _extract_reference(text: str) -> str | None:
    """ดึงเลขอ้างอิงธุรกรรมจากข้อความ OCR (ถ้ามี) — ใช้เป็นกุญแจกันใช้ซ้ำ
    คู่กับ bank_code (ดู SlipEvidence) ไม่ใช่เงื่อนไขอนุมัติ."""
    t = text.lower()
    for pat in _REFERENCE_PATTERNS:
        m = re.search(pat, t)
        if m:
            return m.group(1)
    # fallback: ตัวเลข/ตัวอักษร 8+ หลัก ที่ไม่ใช่เบอร์โทร
    for c in re.findall(r"\b[a-z0-9]{8,}\b", t):
        if c.isdigit() and len(c) == 10 and c.startswith("0"):
            continue
        if not c.isdigit() or len(c) >= 10:
            return c
    return None


def _has_transaction_ref(text: str) -> bool:
    """สลิปจริงต้องมีเลขรายการ/transaction reference."""
    return _extract_reference(text) is not None


def _extract_payee_name(text: str) -> str | None:
    patterns = [
        r"ชื่อผู้รับ[:\s]*([^\n]{2,30})",
        r"payee[:\s]*([^\n]{2,30})",
        r"transfer\s*to[:\s]*([^\n]{2,30})",
        r"to[:\s]*([^\n]{2,30})",
        r"ผู้รับเงิน[:\s]*([^\n]{2,30})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            name = m.group(1).strip().strip(":.- ")
            if len(name) >= 3:
                return name
    return None


def _check_payee_name(text: str) -> bool:
    """ตรวจสอบชื่อผู้รับเงิน (optional — skip ถ้าไม่ได้ตั้ง SHOP_PAYEE_NAMES)."""
    if not SHOP_PAYEE_NAMES:
        return True
    payee = _extract_payee_name(text)
    if payee is None:
        return True
    return any(name.lower() in payee.lower() for name in SHOP_PAYEE_NAMES)


# ── Main Verification (Final Flow v1) ─────────────────────────────

def _log(order, note: str) -> None:
    """Record a note on the order's history (same pattern already used for
    '📤 อัปโหลดสลิป' etc.) — this is what lets an admin see *why* a slip
    landed where it did without digging through the server log, without
    needing to open PaymentVerification directly."""
    from .models import OrderLog
    OrderLog.objects.create(order=order, status_from=order.status, status_to=order.status, note=note)


def _our_own_request_qr(order_total: float) -> str | None:
    """The exact PromptPay QR payload this site would generate to ask a
    customer to pay `order_total` — i.e. the same string shown on the
    order/checkout page. Used to catch the trivial version of slip fraud:
    screenshotting the QR the site itself displayed (a "please pay" QR)
    and re-uploading it as if it were proof of a completed transfer."""
    try:
        from .payment import promptpay_payload
        return promptpay_payload(PROMPTPAY_NUMBER, order_total)
    except Exception as e:
        logger.warning(f"Could not build reference request-QR: {e}")
        return None


def _ensure_verification(order) -> PaymentVerification:
    """1 ออเดอร์มีเคสตรวจสลิป active ได้แค่ 1 อันเสมอ (OneToOneField บังคับ
    ระดับ DB) — ถ้าลูกค้าอัปโหลดหลายรอบระหว่างที่ยัง REVIEW อยู่ ให้ใช้เคส
    เดิมต่อ (แค่เพิ่ม SlipEvidence ใหม่เข้าไป) ไม่สร้างเคสซ้อน

    ใช้ update_or_create (ไม่ใช่ get-then-save ธรรมดา) เพราะถ้ามี 2 คำขอ
    อัปโหลดสลิปพร้อมกันพอดีสำหรับออเดอร์เดียวกันที่ยังไม่เคยมีเคสมาก่อน ทั้ง
    คู่จะพยายามสร้างแถวแรกพร้อมกัน — update_or_create ของ Django จัดการเคส
    ชนกันแบบนี้ให้เอง (retry เป็น update เมื่อเจอ IntegrityError จากอีกฝั่ง
    ที่ insert ไปก่อน) ไม่ปล่อยให้ IntegrityError หลุดออกมาทำให้ทั้งฟังก์ชัน
    crash โดยไม่มี PaymentVerification เหลือให้แอดมินเห็นเลย"""
    verification, _ = PaymentVerification.objects.update_or_create(
        order=order, defaults={},
    )
    return verification


def _finish(order, result: str, reason_code: str, note: str) -> str:
    """บันทึกผลสุดท้ายลง PaymentVerification + OrderLog พร้อมกันทีเดียว
    คืนค่าเป็น "verified"/"pending"/"rejected" ให้ caller (views.py) ใช้ต่อ
    แบบเดิม โดยไม่ต้องรู้จัก PaymentVerification เลย — ใช้ update_or_create
    keyed ด้วย order เสมอ (race-safe เหมือน _ensure_verification) แทนที่จะ
    พึ่งอ็อบเจ็กต์ตัวแปรที่โดนส่งผ่านมา ซึ่งอาจไม่ตรงกับแถวล่าสุดในฐานข้อมูล
    ถ้ามีคำขออื่นแก้ไปพร้อมกัน"""
    verification, _ = PaymentVerification.objects.update_or_create(
        order=order, defaults={"result": result, "reason_code": reason_code},
    )
    _log(order, note)

    alert = verification.needs_admin_alert
    logger.info(
        f"Order #{order.id}: {result} ({reason_code}){' [ALERT]' if alert else ''} — {note}"
    )
    return {"APPROVED": "verified", "REVIEW": "pending", "REJECTED": "rejected"}[result]


def _mark_paid(order, note: str) -> str:
    """Approve the payment: save status=paid + timestamps, log the note,
    notify the customer. Shared by the one auto-approve path below."""
    now = timezone.now()
    Order.objects.filter(pk=order.pk).update(
        status="paid",
        slip_verified_at=now,
        paid_at=now,
    )
    order.refresh_from_db()

    result_str = _finish(order, "APPROVED", "QR_VERIFIED", note)

    from .notify import notify_customer_status_change
    try:
        notify_customer_status_change(order, request=None)
    except Exception as e:
        logger.exception("OCR notify_customer_status_change failed: %s", e)

    return result_str


def auto_verify_payment(order, image_path: str) -> str:
    """
    ตรวจสอบสลิปตามลำดับ "Final Flow v1": PRE-CHECK → QR PARSE → QR VERIFY
    (เงื่อนไขครบทุกข้อ) → AUTO APPROVE / REVIEW / REJECT เสมอ (Fail Closed —
    ถ้าข้อมูลไม่ครบหรือไม่แน่ใจ ต้องตกไปที่ REVIEW ไม่ใช่เดาแล้วอนุมัติเอง)

    จุดเดียวที่ auto-approve เป็น "paid" ได้คือ QR PromptPay ที่ยืนยันครบทุก
    เงื่อนไข: ตรงร้าน + ตรงยอด + ไม่ใช่ QR ขอเงินของระบบเอง (replay) + เวลาใน
    สลิปใกล้เคียงกับตอนสร้างออเดอร์ + ยอดไม่เกินเพดาน auto-approve
    (settings.AUTO_APPROVE_MAX_AMOUNT)

    ทำไมยังยอม auto-approve จาก QR ทั้งที่ปลอมได้: การปลอมต้องมีคนเขียนโค้ด
    สร้าง QR PromptPay ปลอมขึ้นมาเองให้ merchant+ยอดตรงตามสเปก EMVCo (ต้องมี
    ความรู้ระดับหนึ่ง) — ยอมรับความเสี่ยงที่เหลือนี้ไว้ (ดู reason_code
    AMOUNT_OVER_CAP ที่ช่วยจำกัดความเสียหายสูงสุดต่อครั้ง) เพื่อลดงานแอดมินลง

    OCR (ไม่มี QR ยืนยัน) ยังคง**ไม่มีทาง auto-approve ได้เลย** เพราะข้อความ
    ในรูปแก้ไขได้ง่ายกว่า QR payload มาก — จบที่ REVIEW เสมอ พร้อมสรุป
    สัญญาณที่เจอบันทึกไว้ให้แอดมินอ่าน (ลดเวลาที่แอดมินต้องใช้ต่อเคส)

    คืนค่า: "verified" | "pending" | "rejected"
    """
    # ── PRE-CHECK 1: Order ต้องอยู่ในสถานะ pending เท่านั้น ──
    # การอัปโหลดสลิปตรงไปยังออเดอร์ที่ถูกยกเลิก/จ่ายไปแล้วต้องไม่มีผลอะไร
    # เลย — ถ้าเคสนี้เคย APPROVED ไปแล้วจริงๆ ก็ไม่แตะ record เดิม (กันไม่ให้
    # การอัปโหลดซ้ำที่ไม่มีผลไปลบล้างประวัติที่ถูกต้องอยู่แล้ว) — เช็คแบบ
    # อ่านอย่างเดียวตรงนี้ ไม่สร้างแถวใหม่ถ้ายังไม่มี (กันสร้างเคสเปล่าๆ
    # สำหรับออเดอร์ที่ไม่เคยมีใครพยายามจ่ายเลย)
    if order.status != "pending":
        logger.info(f"Order #{order.id}: slip uploaded but status is '{order.status}', not 'pending' — ignoring")
        existing = PaymentVerification.objects.filter(order=order).first()
        if existing and existing.result == "APPROVED":
            _log(order, f"❌ อัปโหลดสลิปซ้ำหลังออเดอร์อนุมัติไปแล้ว (สถานะปัจจุบัน: {order.status}) — ไม่ประมวลผล")
            return "rejected"
        return _finish(
            order, "REJECTED", "ORDER_NOT_PENDING",
            f"❌ อัปโหลดสลิปแต่สถานะออเดอร์ไม่ใช่ 'รอชำระเงิน' (ปัจจุบัน: {order.status}) — ไม่ประมวลผล",
        )

    order_total = float(order.total_price)

    # ── PRE-CHECK 2: โหลดรูปได้จริงไหม ──
    original, processed = _load_image(image_path)
    if original is None:
        logger.warning(f"Order #{order.id}: Cannot load image")
        return _finish(
            order, "REJECTED", "INVALID_FILE",
            "❌ ไฟล์ที่อัปโหลดไม่ใช่รูปภาพที่เปิดได้ — ปฏิเสธอัตโนมัติ",
        )

    # ── PRE-CHECK 3: ไฟล์นี้เคยถูกใช้ยืนยันไปแล้วหรือยัง (hash ทั้งไฟล์) ──
    if _is_reused_slip(image_path):
        logger.warning(f"Order #{order.id}: REUSED SLIP")
        return _finish(
            order, "REJECTED", "DUPLICATE_FILE",
            "❌ ไฟล์สลิปนี้ถูกใช้ไปกับออเดอร์อื่นแล้ว — ปฏิเสธอัตโนมัติ",
        )

    verification = _ensure_verification(order)  # race-safe — ดู docstring

    file_content = _read_slip_bytes(image_path)
    h = hashlib.sha256(file_content).hexdigest()

    try:
        with transaction.atomic():
            evidence = SlipEvidence.objects.create(
                verification=verification,
                file=ContentFile(file_content, name=os.path.basename(image_path)),
                file_hash=h,
            )
    except IntegrityError:
        # แข่งกับอีก request ที่อัปโหลดไฟล์เดียวกันเป๊ะในจังหวะเดียวกันพอดี —
        # unique constraint บน SlipEvidence.file_hash คือตัวปิดจริง จุดเช็ค
        # ข้างบนแค่ลดโอกาสชนกันเฉยๆ
        logger.warning(f"Order #{order.id}: slip_hash race lost — REUSED SLIP")
        return _finish(
            order, "REJECTED", "DUPLICATE_FILE",
            "❌ สลิปนี้ถูกใช้ไปพร้อมกับอีกออเดอร์ในเวลาเดียวกัน — ปฏิเสธอัตโนมัติ",
        )

    # เก็บ hash ไว้ที่ Order ด้วยสำหรับแสดงผลใน admin (informational เฉยๆ —
    # ตัวที่บังคับใช้จริงคือ unique constraint บน SlipEvidence.file_hash)
    try:
        Order.objects.filter(pk=order.pk).update(slip_hash=h)
    except IntegrityError:
        pass

    decoded_qrs = []
    for img in (original, processed):
        if img is None:
            continue
        for qr_data in _decode_qr(img):
            if qr_data not in decoded_qrs:
                decoded_qrs.append(qr_data)

    # ── QR PARSE 1: ตรวจ QR replay ก่อนเสมอ — เอา QR "ขอชำระเงิน" ที่ระบบ
    # เองโชว์ไว้ให้ลูกค้าสแกนจ่าย มาอัปโหลดกลับเป็น "สลิป" ไม่มีการโอนเงิน
    # เกิดขึ้นจริงเลย ──
    own_qr = _our_own_request_qr(order_total)
    if own_qr and own_qr in decoded_qrs:
        logger.warning(f"Order #{order.id}: uploaded slip QR == our own payment-request QR — REJECTED")
        return _finish(
            order, "REJECTED", "TRANSACTION_REPLAY",
            "❌ ตรวจพบว่า QR ในรูปคือ QR ขอชำระเงินของระบบเอง ไม่ใช่หลักฐานว่าโอนเงินแล้ว — ปฏิเสธอัตโนมัติ",
        )

    # ── OCR ทำครั้งเดียวตรงนี้เลย ไม่ว่าจะมี QR ยืนยันได้หรือไม่ — ใช้ทั้ง
    # เป็นกุญแจกันใช้ซ้ำ (bank_code+reference), เช็คช่วงเวลาของธุรกรรม, และ
    # เป็น fallback ตอนไม่มี QR ยืนยัน ──
    ocr_input = processed if processed is not None else original
    ocr_results = _ocr_text(ocr_input)
    text_all = ""
    text_high_conf = ""
    ocr_usable = False
    if ocr_results is not None:
        text_all = " ".join(t for t, _ in ocr_results)
        text_high_conf = _filter_confidence(ocr_results)
        low_conf_count = sum(1 for _, c in ocr_results if c < OCR_CONFIDENCE_MIN)
        total_count = len(ocr_results)
        ocr_usable = not (total_count > 0 and low_conf_count / total_count > 0.7)

    slip_date = None
    ocr_amount = None
    bank_code = ""
    reference = None
    if ocr_usable:
        all_dates = _extract_all_dates(text_all)
        slip_date = all_dates[0] if all_dates else None
        ocr_amount = _extract_amount(text_high_conf) or _extract_amount(text_all)
        bank_code = _extract_bank_code(text_all)
        reference = _extract_reference(text_all)

    evidence.ocr_date = slip_date
    evidence.ocr_amount = ocr_amount
    evidence.ocr_reference = reference or ""
    evidence.bank_code = bank_code
    evidence.reference = reference or ""
    try:
        with transaction.atomic():
            evidence.save(update_fields=["ocr_date", "ocr_amount", "ocr_reference", "bank_code", "reference"])
    except IntegrityError:
        # bank_code+reference ชนกับ SlipEvidence อันอื่นที่เคยใช้ไปแล้ว —
        # แปลว่าธุรกรรมจริงอันเดียวกันถูกครอป/บีบอัดรูปแล้วเอามาใช้ซ้ำ (คนละ
        # ไฟล์ คนละ hash แต่เลขอ้างอิงธุรกรรมเดียวกัน)
        logger.warning(f"Order #{order.id}: DUPLICATE REFERENCE ({bank_code}/{reference})")
        return _finish(
            order, "REJECTED", "DUPLICATE_REFERENCE",
            f"❌ เลขอ้างอิงธุรกรรมนี้ ({bank_code}: {reference}) เคยถูกใช้ไปแล้ว — ปฏิเสธอัตโนมัติ",
        )

    # ── QR VERIFY: เช็คทุก QR ที่ถอดได้ — เจอ ok ตัวแรกถือว่าผ่าน, เจอ
    # wrong_merchant/wrong_amount ปฏิเสธทันที ──
    qr_verified = False
    qr_reasons = []
    matched_tlv = None
    for qr_data in decoded_qrs:
        ok, reason = _verify_qr_merchant(qr_data, order_total)
        if ok:
            qr_verified = True
            matched_tlv = _parse_emv_tlv(qr_data)
            break
        if reason == "wrong_merchant":
            return _finish(
                order, "REJECTED", "WRONG_RECIPIENT",
                "❌ QR ในสลิปไม่ใช่บัญชีร้าน — ปฏิเสธอัตโนมัติ",
            )
        if reason == "wrong_amount":
            return _finish(
                order, "REJECTED", "AMOUNT_MISMATCH",
                f"❌ ยอดเงินใน QR ไม่ตรง (คาด {order_total} บาท) — ปฏิเสธอัตโนมัติ",
            )
        qr_reasons.append(reason)  # "not_emv" หรือ "invalid_qr"

    if qr_verified:
        evidence.qr_data = {"raw": qr_data, "tlv": matched_tlv}
        evidence.save(update_fields=["qr_data"])

        # ── เงื่อนไขที่เหลือก่อนจะ AUTO APPROVE ได้จริง ──
        if slip_date is None:
            # เช็คเวลาธุรกรรมไม่ได้เลย (OCR ใช้ไม่ได้ หรืออ่านวันที่ไม่เจอ)
            # — Fail Closed: ไม่แน่ใจ ต้องตกไปที่ REVIEW ไม่อนุมัติเอง
            return _finish(
                order, "REVIEW", "VERIFICATION_INCOMPLETE",
                "🔍 QR ยืนยันร้าน+ยอดตรง แต่ตรวจสอบวันที่ในสลิปไม่ได้ (OCR อ่านไม่ออก) — รอแอดมินเปิดแอปธนาคารเช็คแล้วยืนยันเอง",
            )

        if not _is_within_transaction_window(slip_date, order.created_at):
            return _finish(
                order, "REJECTED", "STALE_TRANSACTION",
                f"❌ วันที่ในสลิป ({slip_date}) ห่างจากตอนสร้างออเดอร์มากเกินไป — ปฏิเสธอัตโนมัติ",
            )

        if order_total > settings.AUTO_APPROVE_MAX_AMOUNT:
            return _finish(
                order, "REVIEW", "AMOUNT_OVER_CAP",
                f"🔍 QR ยืนยันครบทุกเงื่อนไข แต่ยอด {order_total} บาท เกินเพดาน auto-approve ({settings.AUTO_APPROVE_MAX_AMOUNT} บาท) — รอแอดมินยืนยันเอง",
            )

        return _mark_paid(
            order,
            note=f"🤖 Auto-verify สลิป: QR ยืนยันร้าน+ยอด+เวลาตรงครบทุกเงื่อนไข ({order_total} บาท) — อนุมัติอัตโนมัติ",
        )

    # ── ไม่มี QR ยืนยัน — ใช้ OCR เป็นแค่สัญญาณให้แอดมินอ่าน ไม่อนุมัติเอง ──
    qr_reason_code = "INVALID_QR" if "invalid_qr" in qr_reasons else "QR_NOT_FOUND"
    hints = ["⚠️ ไม่มี QR ยืนยัน" if qr_reason_code == "QR_NOT_FOUND" else "⚠️ พบ QR แต่โครงสร้างข้อมูลผิดปกติ"]

    if ocr_usable:
        if slip_date and not _is_within_transaction_window(slip_date, order.created_at):
            logger.warning(f"Order #{order.id}: Slip too old/off-window (date={slip_date})")
            return _finish(
                order, "REJECTED", "STALE_TRANSACTION",
                f"❌ วันที่ในสลิปเก่าเกินไป ({slip_date}) — ปฏิเสธอัตโนมัติ",
            )
        if slip_date:
            hints.append(f"📅 วันที่ในสลิป: {slip_date}")

        if _has_bank_keywords(text_all):
            hints.append("🏦 พบคำสำคัญธนาคาร")

        if ocr_amount is not None:
            diff = abs(ocr_amount - order_total)
            if diff > 1.0:
                logger.warning(f"Order #{order.id}: Amount mismatch (expected={order_total}, got={ocr_amount})")
                return _finish(
                    order, "REJECTED", "AMOUNT_MISMATCH",
                    f"❌ ยอดเงินในสลิปไม่ตรง (คาด {order_total} เจอ {ocr_amount}) — ปฏิเสธอัตโนมัติ",
                )

            _, consistent = _cross_validate_amount(text_all)
            if not consistent:
                logger.warning(f"Order #{order.id}: Amount values inconsistent across slip")
                return _finish(
                    order, "REJECTED", "AMOUNT_MISMATCH",
                    "❌ ยอดเงินในสลิปไม่สอดคล้องกัน (พบหลายค่าที่ต่างกัน) — ปฏิเสธอัตโนมัติ",
                )

            hints.append(f"💰 ยอด OCR ตรง ({ocr_amount})")

        if reference:
            hints.append("📄 พบเลขอ้างอิงรายการ")

        if not _check_payee_name(text_all):
            logger.warning(f"Order #{order.id}: Payee name mismatch (expected={SHOP_NAME})")

    # ── ไม่มีทางไปถึง APPROVED จากจุดนี้เลย — บันทึกสรุปให้แอดมินอ่านแทน ──
    hint_text = " | ".join(hints)
    return _finish(
        order, "REVIEW", qr_reason_code,
        f"🔍 ตรวจสลิปอัตโนมัติ: {hint_text} — รอแอดมินเปิดแอปธนาคารเช็คแล้วยืนยันเอง",
    )
