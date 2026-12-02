"""สร้างไฟล์ HTML ตัวอย่างบอร์ด Scrum จาก docs/lab4_board.json

ใช้เมื่อต้องการภาพบอร์ดสำหรับนำเสนอ/แนบรายงาน โดยไม่ต้องมีบัญชี Trello

    .\\.venv\\Scripts\\python.exe scripts\\board_preview.py
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "lab4_board.json"
OUT = ROOT / "docs" / "lab4_board_preview.html"

COLORS = {
    "green": "#61bd4f",
    "yellow": "#f2d600",
    "orange": "#ff9f1a",
    "red": "#eb5a46",
    "purple": "#c377e0",
    "blue": "#0079bf",
    "sky": "#00c2e0",
    "lime": "#51e898",
    "black": "#344563",
    "pink": "#ff78cb",
    "grey": "#b3bac5",
}

TYPE_LABEL = {"Story": "US", "Task": "TASK", "Info": "INFO"}


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def label_chip(name: str, colors: dict[str, str]) -> str:
    color = colors.get(name, "#b3bac5")
    text_color = "#1f2937" if name in {"Should", "Could"} else "#ffffff"
    return (
        f'<span class="chip" style="background:{color};color:{text_color}">'
        f"{esc(name)}</span>"
    )


def card_html(card: dict, colors: dict[str, str]) -> str:
    labels = card.get("labels", [])
    chips = "".join(label_chip(name, colors) for name in labels)
    checklist = card.get("checklist") or {}
    items = checklist.get("items") or []
    done = sum(1 for item in items if item.startswith("[x]") or item.startswith("[X]"))
    items_html = "".join(
        f"<li>{esc(item.replace('[x]', '').replace('[X]', '').replace('[ ]', '').strip())}</li>"
        for item in items
    )
    progress = ""
    if items:
        pct = round(done * 100 / len(items)) if items else 0
        progress = (
            f'<div class="progress" title="{done}/{len(items)} เสร็จ"><span style="width:{pct}%"></span></div>'
        )
    desc = esc(card.get("desc", "")).replace("\n", "<br>")
    return f"""
<details class="card">
  <summary>
    <div class="chips">{chips}</div>
    <div class="card-name">{esc(card['name'])}</div>
    <div class="card-meta">{len(items)} งานย่อย</div>
    {progress}
  </summary>
  <div class="card-body">
    <p class="desc">{desc}</p>
    <h4>{esc(checklist.get('name', 'Checklist'))}</h4>
    <ul class="checklist">{items_html}</ul>
  </div>
</details>"""


def build() -> Path:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    colors = {
        spec["name"]: COLORS.get(spec["color"], "#b3bac5")
        for spec in data["labels"]
    }
    cards = data["cards"]
    total_items = sum(len(c.get("checklist", {}).get("items", [])) for c in cards)

    columns = []
    for lst in sorted(data["lists"], key=lambda x: x.get("pos", 0)):
        bucket = [c for c in cards if c["list"] == lst["name"]]
        cards_html = "\n".join(card_html(c, colors) for c in bucket)
        wip = ""
        if "WIP" in lst["name"]:
            wip = '<span class="wip">WIP</span>'
        columns.append(
            f"""
<section class="column">
  <header><h2>{esc(lst['name'])}</h2><span class="count">{len(bucket)}</span>{wip}</header>
  <div class="cards">{cards_html or '<p class="empty">— ว่าง —</p>'}</div>
</section>"""
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(data['board']['name'])} — Preview</title>
<style>
  :root {{
    --bg: #f4f5f7; --ink: #172b4d; --muted: #5e6c84;
    --brand: #b22222; --card: #ffffff; --line: #dfe1e6;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--bg); color: var(--ink);
    font-family: "Sarabun", "Noto Sans Thai", Tahoma, "Segoe UI", sans-serif;
  }}
  header.top {{
    background: linear-gradient(120deg, #7f1d1d, #b22222 55%, #d97706);
    color: #fff; padding: 26px 28px 22px;
  }}
  header.top h1 {{ margin: 0 0 4px; font-size: 24px; }}
  header.top p {{ margin: 0; opacity: .9; font-size: 13px; }}
  .stats {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }}
  .stat {{
    background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.25);
    border-radius: 10px; padding: 8px 12px; font-size: 12px;
  }}
  .stat b {{ font-size: 16px; display: block; }}
  .toolbar {{
    position: sticky; top: 0; z-index: 5; background: #fff;
    border-bottom: 1px solid var(--line); padding: 10px 20px;
    display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
  }}
  .toolbar input {{
    flex: 1 1 260px; max-width: 420px; padding: 8px 12px;
    border: 1px solid #c1c7d0; border-radius: 8px; font: inherit;
  }}
  .toolbar button {{
    padding: 8px 12px; border: 1px solid #c1c7d0; background: #fafbfc;
    border-radius: 8px; cursor: pointer; font: inherit; font-size: 13px;
  }}
  .toolbar button:hover {{ background: #ebecf0; }}
  .board {{
    display: flex; gap: 14px; align-items: flex-start;
    padding: 18px 20px 40px; overflow-x: auto; min-height: 70vh;
  }}
  .column {{
    flex: 0 0 320px; background: #ebecf0; border-radius: 12px;
    padding: 10px; max-height: calc(100vh - 150px); display: flex; flex-direction: column;
  }}
  .column > header {{ display: flex; align-items: center; gap: 8px; padding: 2px 4px 8px; }}
  .column h2 {{ font-size: 13px; margin: 0; flex: 1; line-height: 1.35; }}
  .count {{
    background: #dfe1e6; color: var(--muted); border-radius: 20px;
    font-size: 11px; padding: 1px 8px;
  }}
  .wip {{
    background: #b22222; color: #fff; border-radius: 4px;
    font-size: 9px; letter-spacing: .6px; padding: 2px 5px;
  }}
  .cards {{ overflow-y: auto; display: flex; flex-direction: column; gap: 8px; padding-right: 2px; }}
  .card {{
    background: var(--card); border-radius: 8px; box-shadow: 0 1px 1px rgba(9,30,66,.18);
    font-size: 12px; overflow: hidden;
  }}
  .card summary {{ list-style: none; cursor: pointer; padding: 9px 10px; }}
  .card summary::-webkit-details-marker {{ display: none; }}
  .chips {{ display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 6px; }}
  .chip {{ border-radius: 3px; font-size: 9px; padding: 2px 6px; font-weight: 600; }}
  .card-name {{ font-weight: 600; line-height: 1.4; }}
  .card-meta {{ color: var(--muted); font-size: 10.5px; margin-top: 4px; }}
  .progress {{ height: 4px; background: #ebecf0; border-radius: 3px; margin-top: 6px; overflow: hidden; }}
  .progress span {{ display: block; height: 100%; background: #61bd4f; }}
  .card-body {{ border-top: 1px solid var(--line); padding: 10px; background: #fafbfc; }}
  .desc {{ color: #42526e; line-height: 1.55; font-size: 11.5px; margin: 0 0 10px; }}
  .card-body h4 {{ margin: 0 0 6px; font-size: 11px; text-transform: uppercase; letter-spacing: .4px; color: var(--muted); }}
  .checklist {{ margin: 0; padding: 0; list-style: none; }}
  .checklist li {{
    padding: 4px 0 4px 20px; position: relative; line-height: 1.45;
    border-bottom: 1px dashed #e4e6ea; font-size: 11.5px;
  }}
  .checklist li:last-child {{ border-bottom: 0; }}
  .checklist li::before {{
    content: "☐"; position: absolute; left: 1px; top: 3px; color: #97a0af;
  }}
  .empty {{ color: var(--muted); font-size: 12px; text-align: center; padding: 16px 0; }}
  .hidden {{ display: none !important; }}
  @media print {{
    .toolbar {{ display: none; }}
    .board {{ display: block; overflow: visible; }}
    .column {{ max-height: none; margin-bottom: 12px; break-inside: avoid; }}
    .cards {{ overflow: visible; }}
  }}
</style>
</head>
<body>
<header class="top">
  <h1>{esc(data['board']['name'])}</h1>
  <p>{esc(data['board']['desc'])}</p>
  <div class="stats">
    <div class="stat"><b>{len(data['lists'])}</b>คอลัมน์</div>
    <div class="stat"><b>{len(cards)}</b>การ์ด</div>
    <div class="stat"><b>{total_items}</b>งานย่อยใน checklist</div>
    <div class="stat"><b>132 SP</b>ทั้งโครงการ</div>
    <div class="stat"><b>87 SP</b>MVP (14 Must)</div>
    <div class="stat"><b>4+1</b>Sprint (S0–S4)</div>
  </div>
</header>
<div class="toolbar">
  <input id="q" type="search" placeholder="ค้นหาการ์ด เช่น US-09, OCR, Sprint 3…">
  <button id="expand">เปิดรายละเอียดทั้งหมด</button>
  <button id="collapse">ย่อทั้งหมด</button>
</div>
<main class="board">
{''.join(columns)}
</main>
<script>
  const q = document.getElementById('q');
  const cards = [...document.querySelectorAll('.card')];
  q.addEventListener('input', () => {{
    const term = q.value.trim().toLowerCase();
    cards.forEach(card => {{
      card.classList.toggle('hidden', term && !card.textContent.toLowerCase().includes(term));
    }});
  }});
  document.getElementById('expand').onclick = () => cards.forEach(c => c.open = true);
  document.getElementById('collapse').onclick = () => cards.forEach(c => c.open = false);
</script>
</body>
</html>
"""
    OUT.write_text(html_doc, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"สร้างแล้ว: {path}  ({path.stat().st_size / 1024:.1f} KB)")
