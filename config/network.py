"""Network compatibility helper.

บนเครื่องนี้ DNS ของ generativelanguage.googleapis.com คืนทั้ง IPv6 (8 addresses)
และ IPv4 แต่เส้นทาง IPv6 ใช้ไม่ได้ (ping -6 timeout) — urllib3/requests จะลอง
IPv6 ทีละตัวด้วย timeout 10 วินาที ก่อนค่อย fallback ไป IPv4 ทำให้ทุก request
ติด Gemini/API ภายนอกช้าไปราว 80 วินาที (ตรวจวัดจริง 23 Nov 2026: tcp connect 80.1s,
TLS 0.25s, ping IPv4 28-118ms)

บังคับให้ urllib3 ใช้ AF_INET ตั้งแต่ตอน Django โหลด settings จะแก้ปัญหานี้ได้
ทั้ง Gemini, LINE, OAuth และ requests อื่น ๆ ในโปรเซสเดียวกัน ตั้ง FORCE_IPV4=0
ใน .env ได้ถ้าโฮสต์นั้นมี IPv6 ที่ใช้งานจริง
"""

import os
import socket


def configure():
    if os.getenv("FORCE_IPV4", "1") != "1":
        return
    try:
        import urllib3.util.connection as urllib3_connection
    except ImportError:  # requests/urllib3 ไม่ได้ติดตั้ง — ไม่ต้องทำอะไร
        return
    urllib3_connection.allowed_gai_family = lambda: socket.AF_INET
