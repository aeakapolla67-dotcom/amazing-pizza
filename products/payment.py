import io
import qrcode
import base64


def promptpay_payload(target: str, amount: float | None = None) -> str:
    def f(id_: str, val: str) -> str:
        return f"{id_:02d}{len(val):02d}{val}"

    parts = []
    parts.append(f(0, "01"))
    parts.append(f(1, "12"))

    target_clean = target.replace("-", "").strip()
    is_mobile = target_clean.startswith("0") and len(target_clean) == 10
    if is_mobile:
        target_clean = "0066" + target_clean[1:]

    if len(target_clean) == 13 and not is_mobile:
        merchant_info = f(0, "A000000677010111") + f(2, target_clean)
    else:
        merchant_info = f(0, "A000000677010111") + f(1, target_clean)
    parts.append(f(29, merchant_info))

    parts.append(f(53, "764"))

    if amount is not None:
        parts.append(f(54, f"{amount:.2f}"))

    parts.append(f(58, "TH"))

    raw = "".join(parts) + "6304"
    crc = _crc16(raw.encode())
    return raw + f"{crc:04X}"


def _crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc


def generate_qr_base64(data: str, box_size: int = 6) -> str:
    qr = qrcode.make(data, box_size=box_size)
    buf = io.BytesIO()
    qr.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()
