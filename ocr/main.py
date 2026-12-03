"""OCR microservice — easyocr แยกจาก Django web.

POST /ocr  (multipart, field "image")  ->  {"results": [[text, confidence], ...]}
GET  /health                            ->  {"ok": true, "reader_ready": bool}
"""
import logging

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ocr-service")

app = FastAPI(title="Amazing Pizza OCR", version="1.0")

_reader = None


def get_reader():
    global _reader
    if _reader is None:
        try:
            import easyocr

            _reader = easyocr.Reader(["th", "en"], gpu=False, verbose=False)
            logger.info("EasyOCR reader loaded successfully")
        except Exception as e:  # noqa: BLE001
            logger.warning(f"EasyOCR not available: {e}")
            _reader = False
    return _reader if _reader is not False else None


@app.on_event("startup")
def _warmup():
    # โหลดโมเดลตอน service ขึ้น ครั้งแรกอาจดาวน์โหลดโมเดล (ต้องต่อเน็ต); cache ใน volume
    get_reader()


@app.get("/health")
def health():
    return {"ok": True, "reader_ready": bool(get_reader())}


@app.post("/ocr")
async def ocr(image: UploadFile = File(...)):
    reader = get_reader()
    if reader is None:
        # Fail closed: ไม่มี engine → web จะตกไป REVIEW (ocr_results=None)
        raise HTTPException(status_code=503, detail="OCR engine not available")

    raw = await image.read()
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        # ถ้า web ส่ง PNG ของ processed gray มา ลอง IMREAD_GRAYSCALE
        img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise HTTPException(status_code=400, detail="cannot decode image")

    try:
        results = reader.readtext(img)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"OCR failed: {e}")
        raise HTTPException(status_code=500, detail=f"OCR failed: {e}")

    return {"results": [[item[1], float(item[2])] for item in results]}