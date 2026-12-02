"""ตรวจบอร์ด Trello ของ Lab 4 ว่าตรงกับ docs/lab4_board.json หรือไม่

ใช้:
    .\\.venv\\Scripts\\python.exe scripts\\trello_verify.py --board https://trello.com/b/DX9SESuM/amazing-pizza-senior-project-agile-board

ถ้าไม่ใส่ --board จะใช้ URL จากบอร์ดใน docs/lab4_board.json (ถ้ามี) หรือให้ใส่ board id
ต้องมี TRELLO_KEY / TRELLO_TOKEN ใน environment (หรือส่ง --key / --token)
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from trello_setup import (
    DEFAULT_DATA,
    TrelloClient,
    TrelloError,
    load_data,
    parse_board_id,
)

try:
    import requests
except ImportError:  # pragma: no cover
    print("ยังไม่ได้ติดตั้ง requests — ติดตั้งก่อน: .\\.venv\\Scripts\\python.exe -m pip install requests")
    raise SystemExit(2)

DEFAULT_BOARD = "DX9SESuM"
SHORT_CARD_NAME = 70


class Inspector:
    def __init__(self) -> None:
        self.problems: list[str] = []
        self.warnings: list[str] = []

    def fail(self, message: str) -> None:
        self.problems.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def check(self, ok: bool, label: str, detail: str = "") -> bool:
        mark = "PASS" if ok else "FAIL"
        line = f"  [{mark}] {label}"
        if detail:
            line += f" — {detail}"
        print(line)
        if not ok:
            self.fail(f"{label} {detail}".strip())
        return ok


def short(name: str, limit: int = SHORT_CARD_NAME) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


def verify(client: TrelloClient, data: dict, board_ref: str) -> int:
    board_id = parse_board_id(board_ref)
    board = client.get(
        f"/boards/{board_id}",
        fields="name,url,shortUrl,closed,prefs",
    )
    permission = (board.get("prefs") or {}).get("permissionLevel", "?")

    print("=" * 72)
    print("  ตรวจบอร์ด Trello — Lab 4 (Amazing Pizza)")
    print("=" * 72)
    print(f"  ชื่อบอร์ด : {board.get('name')}")
    print(f"  URL       : {board.get('url') or board.get('shortUrl')}")
    print(f"  สิทธิ์     : {permission} · closed={board.get('closed')}")
    print("")

    api_lists = client.get(f"/boards/{board_id}/lists", fields="name,pos", filter="open")
    api_lists.sort(key=lambda x: x.get("pos", 0))
    api_labels = client.get(f"/boards/{board_id}/labels", fields="name,color")
    api_cards = client.get(
        f"/boards/{board_id}/cards",
        fields="name,desc,idList,idLabels",
        checklists="all",
        filter="open",
    )
    # ไม่ส่ง fields เพื่อให้ Trello แนบ checkItems มาด้วย (ถ้าส่ง fields จะถูกตัดออก)
    api_checklists = client.get(f"/boards/{board_id}/checklists")

    exp_lists = [item["name"] for item in sorted(data["lists"], key=lambda x: x.get("pos", 0))]
    exp_labels = [item["name"] for item in data["labels"]]
    exp_cards = data["cards"]
    exp_by_list: dict[str, list[dict]] = {}
    for card in exp_cards:
        exp_by_list.setdefault(card["list"], []).append(card)
    exp_items = sum(len(c.get("checklist", {}).get("items", [])) for c in exp_cards)

    insp = Inspector()

    # ---- board ----
    print("1) บอร์ด")
    insp.check(board.get("name") == data["board"]["name"], "ชื่อบอร์ดตรงกับ lab4_board.json", board.get("name", ""))
    insp.check(permission == "private", "สิทธิ์บอร์ดเป็น private", permission)
    insp.check(not board.get("closed"), "บอร์ดยังเปิดอยู่ (ไม่ถูก archive)", f"closed={board.get('closed')}")

    # ---- lists ----
    print("\n2) คอลัมน์ (lists)")
    api_list_names = [item["name"] for item in api_lists]
    insp.check(len(api_list_names) == len(exp_lists), "จำนวนคอลัมน์", f"ได้ {len(api_list_names)} / ต้องมี {len(exp_lists)}")
    insp.check(api_list_names == exp_lists, "ชื่อและลำดับคอลัมน์ตรง")
    for name in exp_lists:
        if name not in api_list_names:
            insp.fail(f"ขาดคอลัมน์: {name}")
    for name in api_list_names:
        if name not in exp_lists:
            insp.fail(f"มีคอลัมน์เกิน: {name}")

    # ---- labels ----
    print("\n3) Labels")
    named_api_labels = [item.get("name") for item in api_labels if (item.get("name") or "").strip()]
    unnamed_count = len(api_labels) - len(named_api_labels)
    insp.check(
        len(named_api_labels) == len(exp_labels),
        "จำนวน labels (นับเฉพาะที่มีชื่อ)",
        f"ได้ {len(named_api_labels)} / ต้องมี {len(exp_labels)}",
    )
    if unnamed_count:
        print(f"        (ไม่นับ label เปล่าที่ Trello สร้างให้ {unnamed_count} ตัว)")
    missing_labels = [name for name in exp_labels if name not in named_api_labels]
    extra_labels = [name for name in named_api_labels if name not in exp_labels]
    insp.check(not missing_labels, "label ครบทุกตัว", ", ".join(missing_labels) if missing_labels else "")
    if extra_labels:
        insp.warn(f"label ที่มีบนบอร์ดแต่ไม่มีใน JSON: {', '.join(extra_labels)}")

    # ---- cards ----
    print("\n4) การ์ด (cards)")
    insp.check(len(api_cards) == len(exp_cards), "จำนวนการ์ด", f"ได้ {len(api_cards)} / ต้องมี {len(exp_cards)}")

    api_card_names = {card["name"] for card in api_cards}
    missing_cards = [card["name"] for card in exp_cards if card["name"] not in api_card_names]
    extra_cards = [card["name"] for card in api_cards if card["name"] not in {c["name"] for c in exp_cards}]
    insp.check(not missing_cards, "การ์ดครบทุกใบ", f"ขาด {len(missing_cards)} ใบ" if missing_cards else "")
    for name in missing_cards:
        print(f"        - ขาด: {short(name)}")
    if extra_cards:
        insp.warn(f"การ์ดเกินจาก JSON {len(extra_cards)} ใบ: {', '.join(short(n, 40) for n in extra_cards[:5])}")

    id_to_list = {item["id"]: item["name"] for item in api_lists}
    api_by_list: dict[str, list[dict]] = {}
    for card in api_cards:
        list_name = id_to_list.get(card.get("idList"), "(ไม่ทราบคอลัมน์)")
        api_by_list.setdefault(list_name, []).append(card)

    print("\n5) การ์ดแยกตามคอลัมน์")
    header = f"  {'คอลัมน์':<38}{'ได้':>4}{'ต้องมี':>8}"
    print(header)
    for list_name in api_list_names:
        got = len(api_by_list.get(list_name, []))
        want = len(exp_by_list.get(list_name, []))
        ok = got == want
        print(f"  {'PASS' if ok else 'FAIL'} {list_name:<33}{got:>4}{want:>8}")
        if not ok:
            insp.fail(f"จำนวนการ์ดในคอลัมน์ '{list_name}' ได้ {got} / ต้องมี {want}")
            got_names = {c["name"] for c in api_by_list.get(list_name, [])}
            for card in exp_by_list.get(list_name, []):
                if card["name"] not in got_names:
                    print(f"        - ขาด: {short(card['name'])}")

    # ---- checklist ----
    print("\n6) Checklists")
    print(f"  จำนวน checklist บนบอร์ด: {len(api_checklists)} · ใน JSON: {len(exp_cards)}")
    if len(api_checklists) != len(exp_cards):
        insp.fail(f"จำนวน checklist ได้ {len(api_checklists)} / ต้องมี {len(exp_cards)}")

    cl_by_card = {cl.get("idCard"): cl for cl in api_checklists if cl.get("idCard")}
    api_card_by_name = {card["name"]: card for card in api_cards}
    total_got = total_checked = 0
    item_mismatch: list[str] = []
    no_checklist: list[str] = []
    for exp in exp_cards:
        live = api_card_by_name.get(exp["name"])
        if not live:
            continue
        cl = cl_by_card.get(live["id"])
        got = len((cl or {}).get("checkItems") or [])
        want = len(exp.get("checklist", {}).get("items", []))
        total_got += got
        total_checked += sum(1 for item in (cl or {}).get("checkItems") or [] if item.get("state") == "complete")
        if got != want:
            item_mismatch.append(f"{short(exp['name'], 40)} ({got}/{want})")
        if got == 0:
            no_checklist.append(exp["name"])
    insp.check(not no_checklist, "การ์ดทุกใบมี checklist", f"{len(no_checklist)} ใบไม่มี" if no_checklist else "")
    insp.check(not item_mismatch, "จำนวน checklist item ตรงทุกใบ", f"{len(item_mismatch)} ใบไม่ตรง" if item_mismatch else "")
    for line in item_mismatch:
        print(f"        - ไม่ตรง: {line}")
    insp.check(total_got == exp_items, "checklist item รวม", f"ได้ {total_got} / ต้องมี {exp_items}")
    print(f"  ติ๊กเสร็จแล้ว: {total_checked}/{total_got}")

    # ---- WIP ----
    print("\n7) WIP limit")
    in_progress = [c for c in api_by_list.get("06 · In Progress (WIP ≤ 1)", [])]
    qa = [c for c in api_by_list.get("07 · QA / Review (WIP ≤ 3)", [])]
    insp.check(len(in_progress) <= 1, "In Progress ≤ 1", f"ตอนนี้ {len(in_progress)}")
    insp.check(len(qa) <= 3, "QA/Review ≤ 3", f"ตอนนี้ {len(qa)}")
    if in_progress:
        print(f"  งานที่ค้างใน In Progress: {short(in_progress[0]['name'])}")

    # ---- summary ----
    status = Counter(card.get("due") and "due" or "no-due" for card in api_cards)
    print("\n" + "=" * 72)
    if insp.problems:
        print(f"  ผลตรวจ: ไม่ผ่าน ({len(insp.problems)} ข้อ)")
        for problem in insp.problems:
            print(f"    - {problem}")
    else:
        print("  ผลตรวจ: ผ่านทุกข้อ — บอร์ดตรงกับ lab4_board.json")
    for warning in insp.warnings:
        print(f"  หมายเหตุ: {warning}")
    print("=" * 72)
    return 1 if insp.problems else 0


def load_env_file() -> None:
    """อ่าน .env ที่ root โปรเจกต์ (ถ้ามี) เพื่อดึง TRELLO_KEY / TRELLO_TOKEN"""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(env_path, override=False)


def main() -> int:
    load_env_file()

    parser = argparse.ArgumentParser(description="ตรวจบอร์ด Trello ของ Lab 4 กับ lab4_board.json")
    parser.add_argument("--board", default=os.environ.get("TRELLO_BOARD", DEFAULT_BOARD), help="board id หรือ URL")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="path ของ lab4_board.json")
    parser.add_argument("--key", default=os.environ.get("TRELLO_KEY"), help="Trello API key (หรือ env TRELLO_KEY)")
    parser.add_argument("--token", default=os.environ.get("TRELLO_TOKEN"), help="Trello token (หรือ env TRELLO_TOKEN)")
    args = parser.parse_args()

    key, token = args.key, args.token
    if not key or not token:
        print("ไม่พบ TRELLO_KEY / TRELLO_TOKEN")
        print("ตั้งค่าแล้วรันใหม่ เช่น:")
        print('  $env:TRELLO_KEY="<api-key>"; $env:TRELLO_TOKEN="<token>"')
        print("  .\\.venv\\Scripts\\python.exe scripts\\trello_verify.py")
        return 2

    data = load_data(Path(args.data))
    client = TrelloClient(key, token)
    try:
        return verify(client, data, args.board)
    except TrelloError as exc:
        print(f"\nTrello API error: {exc}")
        return 1
    except requests.RequestException as exc:
        print(f"\nเชื่อมต่อ Trello ไม่ได้: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
