"""แปลง Markdown ของ Lab 4 เป็น .docx (รองรับตาราง, checklist, code block, blockquote)

ใช้:
    .\\.venv\\Scripts\\python.exe scripts\\md_to_docx.py docs\\Lab4_Agile_Execution_Sprint0.md
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "Tahoma"
CODE_FONT = "Consolas"
BRAND = RGBColor(0xB2, 0x22, 0x22)
DARK_BLUE = RGBColor(0x1F, 0x38, 0x64)
BLUE = RGBColor(0x2E, 0x74, 0xB5)
GREY = RGBColor(0x59, 0x59, 0x59)

INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def set_run_font(run, name: str, size: float | None = None, bold: bool | None = None,
                 color: RGBColor | None = None, italic: bool | None = None):
    run.font.name = name
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)


def add_inline(paragraph, text: str, size: float = 10.5, color: RGBColor | None = None,
               base_bold: bool = False):
    parts = INLINE_RE.split(text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = paragraph.add_run(part[2:-2])
            set_run_font(run, BODY_FONT, size, bold=True, color=color)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, CODE_FONT, size - 0.5, bold=base_bold, color=RGBColor(0xC7, 0x25, 0x4E))
        elif part.startswith("[") and "](" in part and part.endswith(")"):
            label = part[1:part.index("]")]
            run = paragraph.add_run(label)
            set_run_font(run, BODY_FONT, size, bold=base_bold, color=color)
        else:
            run = paragraph.add_run(part)
            set_run_font(run, BODY_FONT, size, bold=base_bold, color=color)


def shade(paragraph_or_cell, hex_color: str):
    element = paragraph_or_cell._element
    if element.tag == qn("w:tc"):
        tc_pr = element.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), hex_color)
        tc_pr.append(shd)
    else:
        p_pr = element.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), hex_color)
        p_pr.append(shd)


def add_bottom_border(paragraph, color: str = "B22222", size: int = 8):
    p_pr = paragraph._element.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def add_left_border(paragraph, color: str = "B22222"):
    p_pr = paragraph._element.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "18")
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), color)
    p_bdr.append(left)
    p_pr.append(p_bdr)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_run_font(run, BODY_FONT, 9, color=GREY)


def add_heading(doc, text: str, level: int):
    p = doc.add_paragraph()
    sizes = {1: 16, 2: 13, 3: 11.5, 4: 11}
    colors = {1: BRAND, 2: DARK_BLUE, 3: BLUE, 4: GREY}
    p.paragraph_format.space_before = Pt(16 if level == 1 else 12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    add_inline(p, text, size=sizes.get(level, 11), color=colors.get(level, GREY), base_bold=True)
    for run in p.runs:
        run.bold = True
    if level == 1:
        add_bottom_border(p, "D9D9D9", 6)
    return p


def add_body(doc, text: str, indent_cm: float = 0.0):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    if indent_cm:
        p.paragraph_format.left_indent = Cm(indent_cm)
    add_inline(p, text)
    return p


def add_bullet(doc, text: str, level: int = 0):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    if level:
        p.paragraph_format.left_indent = Cm(0.63 * (level + 1))
    add_inline(p, text)
    return p


def add_numbered(doc, number: str, text: str, level: int = 0):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.left_indent = Cm(0.75 + 0.63 * level)
    p.paragraph_format.first_line_indent = Cm(-0.5)
    add_inline(p, f"{number}. {text}")
    return p


def add_quote(doc, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.right_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    add_left_border(p)
    shade(p, "FFF4E5")
    add_inline(p, text, size=10, color=RGBColor(0x40, 0x40, 0x40))
    for run in p.runs:
        run.italic = True


def add_code_block(doc, lines: list[str]):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    shade(p, "F2F2F2")
    for index, line in enumerate(lines):
        run = p.add_run(line if line else " ")
        set_run_font(run, CODE_FONT, 9, color=RGBColor(0x1F, 0x1F, 0x1F))
        if index < len(lines) - 1:
            run.add_break()


def add_table(doc, rows: list[list[str]], header: bool = True):
    cols = max(len(r) for r in rows)
    table = doc.add_table(rows=0, cols=cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        for col_index in range(cols):
            text = row[col_index] if col_index < len(row) else ""
            cell = cells[col_index]
            cell.paragraphs[0].text = ""
            parts = text.split("<br>")
            for part_index, part in enumerate(parts):
                para = cell.paragraphs[0] if part_index == 0 else cell.add_paragraph()
                para.paragraph_format.space_after = Pt(1)
                para.paragraph_format.line_spacing = 1.0
                add_inline(para, part.strip(), size=8.5, base_bold=(header and row_index == 0))
            if header and row_index == 0:
                shade(cell, "F2DCDB")
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.bold = True

    # ทำ header ซ้ำเมื่อตารางข้ามหน้า
    if header and len(table.rows) > 1:
        tr_pr = table.rows[0]._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = 1.0
    return table


def parse_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    index = start
    while index < len(lines) and lines[index].strip().startswith("|"):
        raw = lines[index].strip()
        if re.fullmatch(r"\|[\s:\-|]+\|", raw):
            index += 1
            continue
        if raw.startswith("|"):
            raw = raw[1:]
        if raw.endswith("|"):
            raw = raw[:-1]
        cells = [cell.strip() for cell in raw.split("|")]
        rows.append(cells)
        index += 1
    return rows, index


def is_table_start(lines: list[str], index: int) -> bool:
    return (
        lines[index].strip().startswith("|")
        and index + 1 < len(lines)
        and re.fullmatch(r"\|[\s:\-|]+\|", lines[index + 1].strip()) is not None
    )


def build(md_path: Path, docx_path: Path):
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    doc = Document()
    section = doc.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21.0)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(1.8)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(10.5)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), BODY_FONT)

    doc.core_properties.title = "Lab 4: Agile Execution & Sprint 0 Setup — Amazing Pizza"
    doc.core_properties.author = "นายเอกพล แรกเรียง (67114540666)"
    doc.core_properties.subject = "1145 102 Software Engineering"

    # footer
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run("Amazing Pizza · Lab 4 · หน้า ")
    set_run_font(run, BODY_FONT, 9, color=GREY)
    add_page_number(footer)

    # ---------- หน้าแรก ----------
    title = lines[0].lstrip("# ").strip()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(90)
    p.paragraph_format.space_after = Pt(18)
    add_inline(p, title, size=22, color=BRAND, base_bold=True)
    for r in p.runs:
        r.bold = True

    # metadata จนถึงเส้น --- แรก
    index = 1
    intro_done = False
    while index < len(lines):
        line = lines[index].strip()
        if line == "---":
            break
        if line == ">":
            index += 1
            continue
        if line.startswith("> "):
            add_quote(doc, line[2:].strip())
            intro_done = True
        elif line:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, line, size=11)
        index += 1

    # page break หลังหน้าแรก
    doc.add_page_break()
    index = index + 1 if index < len(lines) else index

    # ---------- เนื้อหา ----------
    in_code = False
    code_lines: list[str] = []

    while index < len(lines):
        raw = lines[index]
        stripped = raw.strip()

        if stripped.startswith("```"):
            if in_code:
                add_code_block(doc, code_lines)
                code_lines = []
                in_code = False
            else:
                in_code = True
            index += 1
            continue

        if in_code:
            code_lines.append(raw)
            index += 1
            continue

        if not stripped:
            index += 1
            continue

        if stripped == "---":
            rule = doc.add_paragraph()
            rule.paragraph_format.space_before = Pt(4)
            rule.paragraph_format.space_after = Pt(4)
            add_bottom_border(rule, "D9D9D9", 6)
            index += 1
            continue

        if is_table_start(lines, index):
            rows, index = parse_table(lines, index)
            add_table(doc, rows)
            continue

        heading_match = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            add_heading(doc, heading_match.group(2).strip(), level)
            index += 1
            continue

        if stripped.startswith(">"):
            quote_text = stripped.lstrip("> ").strip()
            if quote_text:
                add_quote(doc, quote_text)
            index += 1
            continue

        bullet_match = re.match(r"^(\s*)-\s+(.*)$", raw)
        if bullet_match:
            indent = len(bullet_match.group(1)) // 2
            body = bullet_match.group(2).strip()
            body = body.replace("[ ]", "☐").replace("[x]", "☑").replace("[X]", "☑")
            add_bullet(doc, body, level=min(indent, 2))
            index += 1
            continue

        num_match = re.match(r"^(\s*)(\d+)\.\s+(.*)$", raw)
        if num_match:
            indent = len(num_match.group(1)) // 2
            add_numbered(doc, num_match.group(2), num_match.group(3).strip(), level=min(indent, 2))
            index += 1
            continue

        add_body(doc, stripped)
        index += 1

    if code_lines:
        add_code_block(doc, code_lines)

    doc.save(str(docx_path))
    return doc


def main() -> int:
    if len(sys.argv) < 2:
        print("ใช้: python scripts/md_to_docx.py <input.md> [output.docx]")
        return 2
    md_path = Path(sys.argv[1])
    if not md_path.is_file():
        print(f"ไม่พบไฟล์: {md_path}")
        return 2
    docx_path = Path(sys.argv[2]) if len(sys.argv) > 2 else md_path.with_suffix(".docx")
    build(md_path, docx_path)
    print(f"สร้างแล้ว: {docx_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
