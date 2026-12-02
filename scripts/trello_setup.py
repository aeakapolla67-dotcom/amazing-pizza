"""สร้าง Trello Board สำหรับ Lab 4 (Amazing Pizza) จากไฟล์ docs/lab4_board.json

ทำอะไรให้:
  1) สร้างบอร์ดใหม่ (หรือใช้บอร์ดเดิมที่ระบุ)
  2) สร้าง 9 คอลัมน์ + 12 labels
  3) สร้าง 37 การ์ด พร้อม description, labels และ checklist ย่อย

วิธีใช้ (PowerShell):
  # 1) ดูตัวอย่างก่อน (ไม่เรียก API ไม่ต้องมี key)
  .\\.venv\\Scripts\\python.exe scripts\\trello_setup.py --dry-run

  # 2) สร้างจริงแบบง่าย — สคริปต์จะถาม key/token ให้เอง
  .\\.venv\\Scripts\\python.exe scripts\\trello_setup.py --apply

  # หรือตั้ง environment variable เองแล้วรัน
  $env:TRELLO_KEY="<api-key>"
  $env:TRELLO_TOKEN="<token>"
  .\\.venv\\Scripts\\python.exe scripts\\trello_setup.py --apply

  # ใช้บอร์ดเดิม (id หรือ URL) และเพิ่มเฉพาะการ์ดที่ยังไม่มี
  .\\.venv\\Scripts\\python.exe scripts\\trello_setup.py --apply --board https://trello.com/b/AbCd1234/amazing-pizza

  # ทำเครื่องหมาย checklist ว่าเสร็จทั้งหมด (ใช้เมื่อต้องการแสดงสถานะ as-built)
  .\\.venv\\Scripts\\python.exe scripts\\trello_setup.py --apply --mark-done

ขอ API key (Trello เปลี่ยนระบบปี 2026):
  1) เปิด https://trello.com/apps/admin แล้วล็อกอิน
  2) กด New → เลือก "My app doesn't use Power-Up capabilities"
     → ตั้งชื่อ app → Create
  3) เปิด app → แท็บ Trello Auth → Generate a new API Key
ขอ token: กดลิงก์ "Token" ข้าง API Key (เลือก expiration=never, scope=read,write)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import webbrowser
from pathlib import Path

# ให้คอนโซล Windows แสดงภาษาไทยได้โดยไม่ crash
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import requests
except ImportError:  # pragma: no cover
    print("ไม่พบไลบรารี requests — ติดตั้งก่อน: .\\.venv\\Scripts\\python.exe -m pip install requests")
    raise SystemExit(1)

API = "https://api.trello.com/1"
DEFAULT_DATA = Path(__file__).resolve().parent.parent / "docs" / "lab4_board.json"
REQUEST_DELAY = 0.15  # Trello จำกัด 100 requests/10s ต่อ token


class TrelloError(RuntimeError):
    pass


class TrelloClient:
    def __init__(self, key: str, token: str):
        self.key = key
        self.token = token
        self.session = requests.Session()

    def call(self, method: str, path: str, **params):
        params.update({"key": self.key, "token": self.token})
        url = f"{API}{path}"
        resp = self.session.request(method, url, params=params, timeout=30)
        if resp.status_code >= 400:
            raise TrelloError(
                f"{method} {path} -> HTTP {resp.status_code}: {resp.text[:400]}"
            )
        time.sleep(REQUEST_DELAY)
        if resp.content:
            return resp.json()
        return None

    def get(self, path: str, **params):
        return self.call("GET", path, **params)

    def post(self, path: str, **params):
        return self.call("POST", path, **params)


def load_data(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"ไม่พบไฟล์ข้อมูล: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"JSON ไม่ถูกต้อง: {exc}")
    for key in ("board", "lists", "labels", "cards"):
        if key not in data:
            raise SystemExit(f"ไฟล์ข้อมูลขาดคีย์ '{key}'")
    return data


def parse_board_id(value: str) -> str:
    value = value.strip()
    match = re.search(r"trello\.com/b/([A-Za-z0-9]+)", value)
    if match:
        return match.group(1)
    if not re.fullmatch(r"[A-Za-z0-9]+", value):
        raise SystemExit(f"board id/URL ไม่ถูกต้อง: {value}")
    return value


def summarize(data: dict) -> None:
    cards = data["cards"]
    total_items = sum(len(c.get("checklist", {}).get("items", [])) for c in cards)
    print(f"บอร์ด: {data['board']['name']}")
    print(f"คอลัมน์: {len(data['lists'])} · labels: {len(data['labels'])} · การ์ด: {len(cards)} · checklist items: {total_items}")
    print("")
    for lst in sorted(data["lists"], key=lambda x: x.get("pos", 0)):
        bucket = [c for c in cards if c["list"] == lst["name"]]
        print(f"  {lst['name']:<38} {len(bucket):>2} การ์ด")
        for card in bucket:
            items = len(card.get("checklist", {}).get("items", []))
            label_txt = ", ".join(card.get("labels", []))
            print(f"      - {card['name']}  [{items} tasks]  ({label_txt})")
    print("")


def ensure_labels(client: TrelloClient, board_id: str, labels: list[dict]) -> dict[str, str]:
    existing = {
        (label.get("name") or ""): label["id"]
        for label in client.get(f"/boards/{board_id}/labels", fields="name,color,id")
    }
    mapping: dict[str, str] = {}
    for spec in labels:
        name = spec["name"]
        if name in existing:
            mapping[name] = existing[name]
            print(f"  = label มีอยู่แล้ว: {name}")
            continue
        created = client.post(f"/boards/{board_id}/labels", name=name, color=spec["color"])
        mapping[name] = created["id"]
        print(f"  + label: {name} ({spec['color']})")
    return mapping


def ensure_lists(client: TrelloClient, board_id: str, lists: list[dict]) -> dict[str, str]:
    existing = {
        item["name"]: item["id"]
        for item in client.get(f"/boards/{board_id}/lists", fields="name,id")
    }
    mapping: dict[str, str] = {}
    for spec in sorted(lists, key=lambda x: x.get("pos", 0)):
        name = spec["name"]
        if name in existing:
            mapping[name] = existing[name]
            print(f"  = list มีอยู่แล้ว: {name}")
            continue
        created = client.post(
            f"/boards/{board_id}/lists",
            name=name,
            pos=spec.get("pos", "bottom"),
        )
        mapping[name] = created["id"]
        print(f"  + list: {name}")
    return mapping


def existing_card_names(client: TrelloClient, board_id: str) -> set[str]:
    cards = client.get(f"/boards/{board_id}/cards", fields="name")
    return {card["name"] for card in cards}


def create_board(client: TrelloClient, data: dict) -> dict:
    return client.post(
        "/boards/",
        name=data["board"]["name"],
        desc=data["board"]["desc"],
        defaultLists="false",
        prefs_permissionLevel="private",
    )


def create_cards(
    client: TrelloClient,
    board_id: str,
    cards: list[dict],
    list_ids: dict[str, str],
    label_ids: dict[str, str],
    mark_done: bool,
) -> None:
    done_names = existing_card_names(client, board_id)
    created = skipped = 0

    for index, card in enumerate(cards, start=1):
        if card["name"] in done_names:
            print(f"  = ข้ามการ์ดที่มีอยู่แล้ว: {card['name']}")
            skipped += 1
            continue

        list_id = list_ids[card["list"]]
        label_ids_for_card = ",".join(label_ids[name] for name in card.get("labels", []))
        payload = {
            "idList": list_id,
            "name": card["name"],
            "desc": card.get("desc", ""),
            "pos": "bottom",
        }
        if label_ids_for_card:
            payload["idLabels"] = label_ids_for_card

        trello_card = client.post("/cards", **payload)

        checklist = card.get("checklist") or {}
        items = checklist.get("items") or []
        if items:
            cl = client.post(
                "/checklists",
                idCard=trello_card["id"],
                name=checklist.get("name", "Checklist"),
                pos="bottom",
            )
            for pos, item_name in enumerate(items, start=1):
                client.post(
                    f"/checklists/{cl['id']}/checkItems",
                    name=item_name,
                    pos=pos,
                    checked="true" if mark_done else "false",
                )

        print(f"  + [{index:02d}/{len(cards)}] {card['name']}  ({len(items)} tasks)")
        created += 1

    print("")
    print(f"สร้างการ์ดใหม่ {created} ใบ · ข้าม {skipped} ใบ")


def prompt_credentials(key: str | None, token: str | None) -> tuple[str | None, str | None]:
    """ถาม key/token ทางหน้าจอเมื่อรันใน terminal (ทำครั้งเดียว)"""
    if not sys.stdin.isatty():
        return key, token

    print("")
    print("=" * 72)
    print("  ขั้นตอนขอ Key/Token (ทำครั้งเดียว ใช้เวลาประมาณ 1 นาที)")
    print("=" * 72)

    if not key:
        print("1) เปิดหน้า https://trello.com/apps/admin แล้วล็อกอิน Trello")
        print("2) กด New → เลือก 'My app doesn't use Power-Up capabilities'")
        print("   → ตั้งชื่อ app → Create")
        print("3) เปิด app → แท็บ Trello Auth → Generate a new API Key")
        print("4) คัดลอก API Key")
        try:
            webbrowser.open("https://trello.com/apps/admin")
        except Exception:
            pass
        try:
            key = input("วาง API Key แล้วกด Enter: ").strip()
        except EOFError:
            return None, None
    if not key:
        return None, None

    if not token:
        token_url = (
            "https://trello.com/1/authorize?expiration=never&scope=read,write"
            f"&response_type=token&name=AmazingPizzaLab4&key={key}"
        )
        print("")
        print("3) เปิดลิงก์ด้านล่าง แล้วกด Allow/Authorize")
        print(token_url)
        try:
            webbrowser.open(token_url)
        except Exception:
            pass
        try:
            token = input("วาง Token แล้วกด Enter: ").strip()
        except EOFError:
            token = ""
    return key, token


def main() -> int:
    parser = argparse.ArgumentParser(description="สร้าง Trello board สำหรับ Lab 4")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="path ของ lab4_board.json")
    parser.add_argument("--board", default=None, help="board id หรือ URL (ถ้าไม่ใส่จะสร้างบอร์ดใหม่)")
    parser.add_argument("--key", default=os.environ.get("TRELLO_KEY"), help="Trello API key (หรือ env TRELLO_KEY)")
    parser.add_argument("--token", default=os.environ.get("TRELLO_TOKEN"), help="Trello token (หรือ env TRELLO_TOKEN)")
    parser.add_argument("--apply", action="store_true", help="สร้างจริง (ถ้าไม่ใส่จะเป็น dry-run)")
    parser.add_argument("--mark-done", action="store_true", help="ติ๊ก checklist ทุกข้อว่าเสร็จ")
    parser.add_argument("--dry-run", action="store_true", help="บังคับโหมด preview")
    args = parser.parse_args()

    data = load_data(Path(args.data))
    dry_run = (not args.apply) or args.dry_run

    print("=" * 72)
    print("  Amazing Pizza — Trello Board Setup (Lab 4)")
    print("=" * 72)
    summarize(data)

    if dry_run:
        print("DRY RUN — ยังไม่เรียก Trello API และไม่มีการเปลี่ยนแปลงใด ๆ")
        print("เพิ่ม --apply เพื่อสร้างบอร์ดจริง (ต้องมี TRELLO_KEY / TRELLO_TOKEN)")
        return 0

    key, token = args.key, args.token
    if not key or not token:
        key, token = prompt_credentials(key, token)

    if not key or not token:
        print("ไม่พบ TRELLO_KEY / TRELLO_TOKEN")
        print("สร้าง app ที่ https://trello.com/apps/admin เพื่อขอ API Key แล้วรันอีกครั้งด้วย --apply")
        return 2

    if not args.mark_done and sys.stdin.isatty():
        try:
            answer = input(
                "\nติ๊ก checklist ทุกข้อว่า “เสร็จแล้ว” หรือไม่? (y/N): "
            ).strip().lower()
        except EOFError:
            answer = ""
        args.mark_done = answer in {"y", "yes"}

    client = TrelloClient(key, token)

    try:
        if args.board:
            board_id = parse_board_id(args.board)
            board = client.get(f"/boards/{board_id}", fields="name,url,shortUrl")
            print(f"ใช้บอร์ดเดิม: {board['name']}")
        else:
            print("สร้างบอร์ดใหม่...")
            board = create_board(client, data)
            board_id = board["id"]
            print(f"  + board: {board['name']}")

        print("\nสร้าง labels...")
        label_ids = ensure_labels(client, board_id, data["labels"])

        print("\nสร้าง lists...")
        list_ids = ensure_lists(client, board_id, data["lists"])

        print("\nสร้างการ์ด + checklists...")
        create_cards(client, board_id, data["cards"], list_ids, label_ids, args.mark_done)

        url = board.get("url") or board.get("shortUrl") or f"https://trello.com/b/{board_id}"
        print("")
        print("=" * 72)
        print(f"เสร็จแล้ว: {url}")
        print("คัดลอก URL นี้ใส่ docs/Lab4_Agile_Execution_Sprint0.md และใบงาน")
        print("=" * 72)
        return 0

    except TrelloError as exc:
        print(f"\nTrello API error: {exc}")
        return 1
    except requests.RequestException as exc:
        print(f"\nเชื่อมต่อ Trello ไม่ได้: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
