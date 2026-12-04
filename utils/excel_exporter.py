import math
import os
import re
from typing import Any, Dict, List, Optional

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from utils.analyzer import score_applicant
from utils.normalizer import (
    DIRECTION_THEMES,
    STATUS_META,
    group_and_sort_applicants,
    now_tashkent_str,
)

FONT_FAMILY = "Calibri"

NAVY_DARK = "0F172A"
SLATE_SUB = "1E293B"
SLATE_HDR = "334155"
BORDER_LIGHT = "CBD5E1"
BORDER_MED = "94A3B8"
ZEBRA_ALT = "F8FAFC"
FOOTER_BG = "EEF2F7"
WHITE = "FFFFFF"
TEXT_MAIN = "0F172A"
TEXT_MUTED = "64748B"
LINK_BLUE = "1D4ED8"

THIN_SIDE = Side(style="thin", color=BORDER_LIGHT)
MED_SIDE = Side(style="medium", color=NAVY_DARK)
ACCENT_BOTTOM = Side(style="medium", color=BORDER_MED)
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

_DIRECTION_HEADERS = [
    ("№", 6, "center"),
    ("ID", 8, "center"),
    ("To'ldirilgan sanasi", 20, "center"),
    ("Holat", 22, "center"),
    ("Ball", 12, "center"),
    ("F.I.O", 29, "left"),
    ("Telefon", 22, "center"),
    ("Telegram", 23, "center"),
    ("Dasturlar va darajasi", 38, "left"),
    ("Ish tajribasi", 23, "left"),
    ("Ma'lumoti", 30, "left"),
    ("Yoshi", 15, "center"),
    ("Hudud", 22, "left"),
    ("Yashash joyi", 18, "center"),
    ("Rus tili", 16, "center"),
    ("Ingliz tili", 16, "center"),
    ("Kompyuter", 24, "left"),
    ("Haydovchilik", 32, "left"),
    ("Komandirovka", 26, "left"),
    ("Qo'shimcha ish", 26, "left"),
    ("Kutilayotgan maosh", 22, "center"),
    ("Portfolio / Rezyume", 44, "left"),
    ("Bot tavsiyasi", 42, "left"),
]


def _safe_sheet_title(name: str) -> str:
    invalid = set(r"\/?*[] :")
    cleaned = "".join(ch if ch not in invalid or ch == " " else "-" for ch in name).strip()
    return (cleaned or "List")[:31]


def _compact_excel_text(text: str) -> str:
    """Excel katakchasida ortiqcha bo'sh qatorlar sabab matn qirqilib qolmasligi uchun ixchamlashtiradi."""
    if not text:
        return ""
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in str(text).splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _format_programs_multiline(item: Dict[str, Any]) -> str:
    """Dasturlar ro'yxatini har bir dastur alohida qatorda aniq ko'rinadigan qilib formatlaydi."""
    prog_list = item.get("programs_list") or []
    if prog_list:
        return "\n".join(f"• {name}: {pct_str}" for name, _, pct_str in prog_list)
    return _compact_excel_text(item.get("programs_display") or "Ko'rsatilmadi")


def _calc_row_height(values: List[Any], col_specs: List[tuple], min_height: int = 30) -> int:
    max_lines = 1
    for val, (_, width, align_dir) in zip(values, col_specs):
        text = str(val or "")
        if not text:
            continue
        pad = 5 if align_dir == "left" else 3
        # Calibri 10pt o'zbek/kirill harflari uchun 0.84 koeffitsient matn kesilishining oldini oladi
        effective_w = max(8, int((width - pad) * 0.84))
        total_lines = 0
        for line in text.split("\n"):
            total_lines += max(1, math.ceil(len(line) / effective_w))
        if total_lines > max_lines:
            max_lines = total_lines
    return min(408, max(min_height, max_lines * 15 + 14))


def _apply_print_setup(ws, landscape: bool = True, title_rows: Optional[str] = None) -> None:
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE if landscape else ws.ORIENTATION_PORTRAIT
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    if title_rows:
        ws.print_title_rows = title_rows


def _style_merged_row(ws, row: int, col_start: int, col_end: int, fill_hex: str, border: Border) -> None:
    fill = PatternFill("solid", fgColor=fill_hex)
    for col_i in range(col_start, col_end + 1):
        cell = ws.cell(row=row, column=col_i)
        cell.fill = fill
        cell.border = border


def _score_style(score: int) -> tuple:
    if score >= 80:
        return ("D1FAE5", "065F46")
    if score >= 65:
        return ("DBEAFE", "1E40AF")
    if score >= 50:
        return ("FEF3C7", "92400E")
    return ("FEE2E2", "991B1B")


def _build_summary_sheet(
    wb: openpyxl.Workbook,
    ordered_dirs: List[str],
    grouped: Dict[str, List[Dict[str, Any]]],
    generated_at: str,
    filter_info: Optional[str] = None,
) -> None:
    ws = wb.active
    ws.title = "Umumiy hisobot"
    ws.sheet_properties.tabColor = NAVY_DARK
    ws.views.sheetView[0].showGridLines = False
    _apply_print_setup(ws, landscape=True, title_rows="1:2")

    overview_cols = [
        ("№", 6, "center"),
        ("ID", 8, "center"),
        ("To'ldirilgan sanasi", 20, "center"),
        ("Yo'nalish", 19, "center"),
        ("Holat", 22, "center"),
        ("Ball", 13, "center"),
        ("F.I.O", 29, "left"),
        ("Telefon", 22, "center"),
        ("Telegram", 23, "center"),
        ("Ish tajribasi", 23, "left"),
        ("Kutilayotgan maosh", 22, "center"),
        ("Portfolio / Rezyume", 44, "left"),
    ]
    total_cols = len(overview_cols)  # 12 (A..L)

    all_items = [item for d in ordered_dirs for item in grouped[d]]
    all_items.sort(key=lambda x: (x["sort_ts"], x["id"] or 0))

    total_cnt = len(all_items)
    new_cnt = sum(1 for x in all_items if x["status"] == "new")
    acc_cnt = sum(1 for x in all_items if x["status"] == "accepted")
    rej_cnt = sum(1 for x in all_items if x["status"] == "rejected")
    avg_all = round(sum(x["analysis"]["score"] for x in all_items) / total_cnt) if total_cnt else 0
    top_cnt = sum(1 for x in all_items if x["analysis"]["score"] >= 80)

    # 1. Yuqori sarlavha banneri (A1:L2)
    ws.merge_cells("A1:L1")
    title_cell = ws["A1"]
    title_cell.value = "LUMARC | HR — NOMZODLAR BAZASI VA REZYUMELAR HISOBOTI"
    title_cell.font = Font(name=FONT_FAMILY, size=16, bold=True, color=WHITE)
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 1, 1, total_cols, NAVY_DARK, Border(top=MED_SIDE, left=MED_SIDE, right=MED_SIDE))
    ws.row_dimensions[1].height = 38

    ws.merge_cells("A2:L2")
    sub_cell = ws["A2"]
    extra_filter = f"   |   {filter_info}" if filter_info else ""
    sub_cell.value = (
        f"Shakllantirilgan sana: {generated_at} (Toshkent vaqti){extra_filter}   |   "
        "Tartib: Eskilar (1, 2...) -> Yangilar (oxiri)"
    )
    sub_cell.font = Font(name=FONT_FAMILY, size=10, italic=True, color="E2E8F0")
    sub_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 2, 1, total_cols, SLATE_SUB, Border(bottom=MED_SIDE, left=MED_SIDE, right=MED_SIDE))
    ws.row_dimensions[2].height = 25
    ws.row_dimensions[3].height = 10

    # 2. 6 ta teng taqsimlangan KPI kartochka (2 ustundan: A:B, C:D, E:F, G:H, I:J, K:L)
    kpi_specs = [
        (1, 2, "JAMI NOMZODLAR", f"{total_cnt} ta", "EFF6FF", "1E3A8A", "93C5FD"),
        (3, 4, "YANGI ARIZALAR", f"{new_cnt} ta", "FEF3C7", "92400E", "FCD34D"),
        (5, 6, "SUHBATGA TAKLIF", f"{acc_cnt} ta", "D1FAE5", "065F46", "6EE7B7"),
        (7, 8, "RAD ETILGANLAR", f"{rej_cnt} ta", "FEE2E2", "991B1B", "FCA5A5"),
        (9, 10, "O'RTACHA BALL", f"{avg_all}/100", "F3E8FF", "5B21B6", "C4B5FD"),
        (11, 12, "TOP NOMZOD (80+)", f"{top_cnt} ta", "ECFEFF", "0F766E", "67E8F9"),
    ]
    ws.row_dimensions[4].height = 22
    ws.row_dimensions[5].height = 34
    for col_s, col_e, label, val_str, bg_hex, fg_hex, bdr_hex in kpi_specs:
        ws.merge_cells(start_row=4, start_column=col_s, end_row=4, end_column=col_e)
        ws.merge_cells(start_row=5, start_column=col_s, end_row=5, end_column=col_e)
        top_c = ws.cell(row=4, column=col_s, value=label)
        top_c.font = Font(name=FONT_FAMILY, size=9, bold=True, color=fg_hex)
        top_c.alignment = Alignment(horizontal="center", vertical="center")

        val_c = ws.cell(row=5, column=col_s, value=val_str)
        val_c.font = Font(name=FONT_FAMILY, size=15, bold=True, color=fg_hex)
        val_c.alignment = Alignment(horizontal="center", vertical="center")

        side_c = Side(style="thin", color=bdr_hex)
        top_thick = Side(style="medium", color=fg_hex)
        fill_kpi = PatternFill("solid", fgColor=bg_hex)
        for col_i in range(col_s, col_e + 1):
            c4 = ws.cell(row=4, column=col_i)
            c5 = ws.cell(row=5, column=col_i)
            c4.fill = fill_kpi
            c5.fill = fill_kpi
            c4.border = Border(
                top=top_thick,
                left=side_c if col_i == col_s else None,
                right=side_c if col_i == col_e else None,
            )
            c5.border = Border(
                bottom=side_c,
                left=side_c if col_i == col_s else None,
                right=side_c if col_i == col_e else None,
            )

    ws.row_dimensions[6].height = 12

    # 3. Yo'nalishlar bo'yicha taqsimot jadvali (A..L)
    ws.merge_cells("A7:L7")
    sec1 = ws["A7"]
    sec1.value = "YO'NALISHLAR BO'YICHA TAQSIMOT VA ENG ZO'R NOMZODLAR (BOT TAVSIYASI)"
    sec1.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_DARK)
    sec1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 7, 1, total_cols, FOOTER_BG, Border(top=THIN_SIDE, bottom=ACCENT_BOTTOM, left=THIN_SIDE, right=THIN_SIDE))
    ws.row_dimensions[7].height = 26

    dir_col_groups = [
        (1, 3, "Yo'nalish", "left"),
        (4, 4, "Jami", "center"),
        (5, 5, "Yangi", "center"),
        (6, 6, "Suhbatga", "center"),
        (7, 7, "O'rtacha ball", "center"),
        (8, 11, "Eng zo'r nomzod (Bot tavsiyasi)", "left"),
        (12, 12, "Alohida list", "center"),
    ]
    ws.row_dimensions[8].height = 28
    for cs, ce, h_text, h_align in dir_col_groups:
        if ce > cs:
            ws.merge_cells(start_row=8, start_column=cs, end_row=8, end_column=ce)
        c = ws.cell(row=8, column=cs, value=h_text)
        c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
        c.alignment = Alignment(horizontal=h_align, vertical="center", indent=1 if h_align == "left" else 0)
        for ci in range(cs, ce + 1):
            cell_m = ws.cell(row=8, column=ci)
            cell_m.fill = PatternFill("solid", fgColor=SLATE_SUB)
            cell_m.border = CELL_BORDER

    row_cursor = 9
    for d in ordered_dirs:
        items = grouped[d]
        theme = DIRECTION_THEMES.get(d, DIRECTION_THEMES["Boshqa"])
        d_new = sum(1 for x in items if x["status"] == "new")
        d_acc = sum(1 for x in items if x["status"] == "accepted")
        d_avg = round(sum(x["analysis"]["score"] for x in items) / len(items)) if items else 0
        sheet_title = _safe_sheet_title(theme["tab_title"] if d in DIRECTION_THEMES else d)

        if items:
            best_item = max(items, key=lambda x: (x["analysis"]["score"], x["analysis"]["avg_skill_pct"], x["sort_ts"]))
            best_str = f"★ #{best_item['id']} {best_item['full_name']} ({best_item['analysis']['score']}/100) — {best_item['expected_salary']}"
        else:
            best_str = "Hozircha nomzod yo'q"

        group_vals = [
            (1, 3, d, "left"),
            (4, 4, len(items), "center"),
            (5, 5, d_new, "center"),
            (6, 6, d_acc, "center"),
            (7, 7, f"{d_avg}/100" if items else "—", "center"),
            (8, 11, best_str, "left"),
            (12, 12, "📑 Listga o'tish ->", "center"),
        ]
        ws.row_dimensions[row_cursor].height = 27
        for cs, ce, val, align_d in group_vals:
            if ce > cs:
                ws.merge_cells(start_row=row_cursor, start_column=cs, end_row=row_cursor, end_column=ce)
            c = ws.cell(row=row_cursor, column=cs, value=val)
            c.alignment = Alignment(horizontal=align_d, vertical="center", indent=1 if align_d == "left" else 0)

            if cs == 1:
                fill_hex = theme["light"]
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=theme["accent"])
            elif cs == 12:
                fill_hex = theme["light"]
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=LINK_BLUE, underline="single")
                c.hyperlink = f"#'{sheet_title}'!A1"
            elif cs == 7 and items:
                sc_bg, sc_fg = _score_style(d_avg)
                fill_hex = sc_bg
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=sc_fg)
            elif cs == 8:
                fill_hex = WHITE
                c.font = Font(name=FONT_FAMILY, size=10, bold=bool(items), color=TEXT_MAIN if items else TEXT_MUTED)
            else:
                fill_hex = WHITE
                c.font = Font(name=FONT_FAMILY, size=10, bold=(cs == 4), color=TEXT_MAIN)

            for ci in range(cs, ce + 1):
                cell_m = ws.cell(row=row_cursor, column=ci)
                cell_m.fill = PatternFill("solid", fgColor=fill_hex)
                cell_m.border = CELL_BORDER

        row_cursor += 1

    # Yo'nalishlar jadvali yakuniy JAMI qatori
    ws.row_dimensions[row_cursor].height = 26
    total_row_vals = [
        (1, 3, "JAMI (BARCHA YO'NALISHLAR)", "left"),
        (4, 4, total_cnt, "center"),
        (5, 5, new_cnt, "center"),
        (6, 6, acc_cnt, "center"),
        (7, 7, f"{avg_all}/100" if total_cnt else "—", "center"),
        (8, 12, f"Rad etilgan: {rej_cnt} ta   |   TOP (80+): {top_cnt} ta", "left"),
    ]
    for cs, ce, val, align_d in total_row_vals:
        if ce > cs:
            ws.merge_cells(start_row=row_cursor, start_column=cs, end_row=row_cursor, end_column=ce)
        c = ws.cell(row=row_cursor, column=cs, value=val)
        c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY_DARK)
        c.alignment = Alignment(horizontal=align_d, vertical="center", indent=1 if align_d == "left" else 0)
        for ci in range(cs, ce + 1):
            cm = ws.cell(row=row_cursor, column=ci)
            cm.fill = PatternFill("solid", fgColor=FOOTER_BG)
            cm.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=ACCENT_BOTTOM, bottom=ACCENT_BOTTOM)
    row_cursor += 1

    ws.row_dimensions[row_cursor].height = 14
    row_cursor += 1

    # 4. Barcha nomzodlarning yagona umumiy jadvali (A..L)
    ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=total_cols)
    sec2 = ws.cell(
        row=row_cursor,
        column=1,
        value="BARCHA NOMZODLAR — YAGONA UMUMIY JADVAL (ESKISIDAN YANGISIGA TARTIBLANGAN: 1, 2 ... N)",
    )
    sec2.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_DARK)
    sec2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, row_cursor, 1, total_cols, FOOTER_BG, Border(top=THIN_SIDE, bottom=ACCENT_BOTTOM, left=THIN_SIDE, right=THIN_SIDE))
    ws.row_dimensions[row_cursor].height = 26
    row_cursor += 1

    header_row = row_cursor
    ws.row_dimensions[header_row].height = 32
    for col_i, (h_text, _, _) in enumerate(overview_cols, 1):
        c = ws.cell(row=header_row, column=col_i, value=h_text)
        c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
        c.fill = PatternFill("solid", fgColor=NAVY_DARK)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = CELL_BORDER
    row_cursor += 1

    for idx, item in enumerate(all_items, 1):
        st = STATUS_META[item["status"]]
        dir_theme = DIRECTION_THEMES.get(item["direction"], DIRECTION_THEMES["Boshqa"])
        score_val = item["analysis"]["score"]
        sc_bg, sc_fg = _score_style(score_val)
        port_clean = _compact_excel_text(item["portfolio_display"])

        row_vals = [
            idx,
            f"#{item['id']}",
            item["created_at_display"],
            item["direction"],
            st["excel_text"],
            f"{score_val}/100",
            item["full_name"],
            item["phone_display"],
            item["username_display"],
            item["experience"],
            item["expected_salary"],
            port_clean,
        ]
        zebra_bg = ZEBRA_ALT if idx % 2 == 0 else WHITE
        for col_i, val in enumerate(row_vals, 1):
            c = ws.cell(row=row_cursor, column=col_i, value=val)
            c.border = CELL_BORDER
            _, _, align_dir = overview_cols[col_i - 1]
            c.alignment = Alignment(
                horizontal=align_dir,
                vertical="center",
                wrap_text=True,
                indent=1 if align_dir == "left" else 0,
            )
            if col_i == 4:
                c.fill = PatternFill("solid", fgColor=dir_theme["light"])
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=dir_theme["accent"])
            elif col_i == 5:
                c.fill = PatternFill("solid", fgColor=st["fill"])
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=st["font"])
            elif col_i == 6:
                c.fill = PatternFill("solid", fgColor=sc_bg)
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=sc_fg)
            elif col_i == 7:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=TEXT_MAIN)
            elif col_i == 8:
                c.number_format = "@"
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                is_missing = item["phone_display"].startswith("Raqam yo'q") or item["phone_display"] == "Kiritilmagan"
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color="991B1B" if is_missing else TEXT_MAIN)
            elif col_i == 9 and item["username"]:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, color=LINK_BLUE)
            elif col_i == 11:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color="065F46")
            elif col_i == 12 and item["portfolio_url"]:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, color=LINK_BLUE, underline="single")
                c.hyperlink = item["portfolio_url"]
            else:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, color=TEXT_MUTED if col_i in (2, 3) else TEXT_MAIN)
        ws.row_dimensions[row_cursor].height = _calc_row_height(row_vals, overview_cols, min_height=30)
        row_cursor += 1

    ws.auto_filter.ref = f"A{header_row}:L{max(header_row, row_cursor - 1)}"
    for col_i, (_, width, _) in enumerate(overview_cols, 1):
        ws.column_dimensions[get_column_letter(col_i)].width = width


def _build_direction_sheet(
    wb: openpyxl.Workbook,
    direction: str,
    items: List[Dict[str, Any]],
    generated_at: str,
) -> None:
    theme = DIRECTION_THEMES.get(direction, DIRECTION_THEMES["Boshqa"])
    sheet_title = _safe_sheet_title(theme["tab_title"] if direction in DIRECTION_THEMES else direction)
    ws = wb.create_sheet(title=sheet_title)
    ws.sheet_properties.tabColor = theme["accent"]
    ws.views.sheetView[0].showGridLines = False
    _apply_print_setup(ws, landscape=True, title_rows="1:4")

    total_col = len(_DIRECTION_HEADERS)
    last_col_letter = get_column_letter(total_col)

    # 1. Yuqori Banner (Row 1) + Umumiy hisobotga qaytish tugma-havolasi
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_col - 2)
    banner = ws.cell(row=1, column=1, value=f"LUMARC | HR — {direction.upper()} NOMZODLARI")
    banner.font = Font(name=FONT_FAMILY, size=15, bold=True, color=WHITE)
    banner.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 1, 1, total_col - 2, theme["accent"], Border(top=MED_SIDE, left=MED_SIDE))

    ws.merge_cells(start_row=1, start_column=total_col - 1, end_row=1, end_column=total_col)
    back_cell = ws.cell(row=1, column=total_col - 1, value="<- Umumiy hisobotga qaytish")
    back_cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=theme["accent"], underline="single")
    back_cell.alignment = Alignment(horizontal="center", vertical="center")
    back_cell.hyperlink = "#'Umumiy hisobot'!A1"
    _style_merged_row(
        ws, 1, total_col - 1, total_col, theme["light"],
        Border(top=MED_SIDE, right=MED_SIDE, left=THIN_SIDE, bottom=THIN_SIDE),
    )
    ws.row_dimensions[1].height = 36

    # 2. Statistik tasma (Row 2)
    new_cnt = sum(1 for x in items if x["status"] == "new")
    acc_cnt = sum(1 for x in items if x["status"] == "accepted")
    rej_cnt = sum(1 for x in items if x["status"] == "rejected")
    avg_sc = round(sum(x["analysis"]["score"] for x in items) / len(items)) if items else 0
    top_sc = sum(1 for x in items if x["analysis"]["score"] >= 80)

    ws.merge_cells(f"A2:{last_col_letter}2")
    sub = ws["A2"]
    sub.value = (
        f"Jami: {len(items)} ta   |   Yangi: {new_cnt} ta   |   Suhbatga: {acc_cnt} ta   |   "
        f"Rad: {rej_cnt} ta   |   O'rtacha ball: {avg_sc}/100   |   TOP (80+): {top_sc} ta   |   "
        f"Tartib: Eskilar (1, 2...) -> Yangilar   |   Sana: {generated_at}"
    )
    sub.font = Font(name=FONT_FAMILY, size=10, bold=True, color=theme["accent"])
    sub.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 2, 1, total_col, theme["light"], Border(bottom=THIN_SIDE, left=MED_SIDE, right=MED_SIDE))
    ws.row_dimensions[2].height = 25

    ws.row_dimensions[3].height = 8

    # 3. Ustun sarlavhalari (Row 4)
    header_row = 4
    ws.row_dimensions[header_row].height = 34
    header_border = Border(
        left=Side(style="thin", color=SLATE_HDR),
        right=Side(style="thin", color=SLATE_HDR),
        top=Side(style="thin", color=SLATE_HDR),
        bottom=Side(style="medium", color=theme["accent"]),
    )
    for col_i, (h_text, _, _) in enumerate(_DIRECTION_HEADERS, 1):
        c = ws.cell(row=header_row, column=col_i, value=h_text)
        c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
        c.fill = PatternFill("solid", fgColor=NAVY_DARK)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = header_border

    # 4. Ma'lumotlar (Row 5+)
    if not items:
        ws.merge_cells(f"A5:{last_col_letter}5")
        empty_c = ws["A5"]
        empty_c.value = f"Hozircha «{direction}» yo'nalishi bo'yicha nomzodlar kelib tushmagan."
        empty_c.font = Font(name=FONT_FAMILY, size=11, italic=True, color=TEXT_MUTED)
        empty_c.alignment = Alignment(horizontal="center", vertical="center")
        _style_merged_row(ws, 5, 1, total_col, ZEBRA_ALT, CELL_BORDER)
        ws.row_dimensions[5].height = 38
    else:
        for idx, item in enumerate(items, 1):
            row_idx = header_row + idx
            st = STATUS_META[item["status"]]
            a = item["analysis"]
            sc_bg, sc_fg = _score_style(a["score"])
            zebra_bg = ZEBRA_ALT if idx % 2 == 0 else WHITE
            port_clean = _compact_excel_text(item["portfolio_display"])
            prog_clean = _format_programs_multiline(item)
            pros_part = ", ".join(a["pros"][:2])
            verdict_str = f"★ {a['tier_label']}\n+ {pros_part}\n→ {a['verdict']}"

            row_vals = [
                idx,
                f"#{item['id']}",
                item["created_at_display"],
                st["excel_text"],
                f"{a['score']}/100",
                item["full_name"],
                item["phone_display"],
                item["username_display"],
                prog_clean,
                item["experience"],
                item["education"],
                item["age_range"],
                item["region"],
                item["housing"],
                item["russian_level"],
                item["english_level"],
                item["device"],
                item["driving"],
                item["trip_ready"],
                item["overtime_ready"],
                item["expected_salary"],
                port_clean,
                verdict_str,
            ]

            for col_i, val in enumerate(row_vals, 1):
                c = ws.cell(row=row_idx, column=col_i, value=val)
                c.border = CELL_BORDER
                _, _, align_dir = _DIRECTION_HEADERS[col_i - 1]
                c.alignment = Alignment(
                    horizontal=align_dir,
                    vertical="center",
                    wrap_text=True,
                    indent=1 if align_dir == "left" else 0,
                )

                if col_i == 4:
                    c.fill = PatternFill("solid", fgColor=st["fill"])
                    c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=st["font"])
                elif col_i == 5:
                    c.fill = PatternFill("solid", fgColor=sc_bg)
                    c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=sc_fg)
                elif col_i == 6:
                    c.fill = PatternFill("solid", fgColor=zebra_bg)
                    c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=TEXT_MAIN)
                elif col_i == 7:
                    c.number_format = "@"
                    c.fill = PatternFill("solid", fgColor=zebra_bg)
                    is_missing = item["phone_display"].startswith("Raqam yo'q") or item["phone_display"] == "Kiritilmagan"
                    c.font = Font(name=FONT_FAMILY, size=10, bold=True, color="991B1B" if is_missing else TEXT_MAIN)
                elif col_i == 8 and item["username"]:
                    c.fill = PatternFill("solid", fgColor=zebra_bg)
                    c.font = Font(name=FONT_FAMILY, size=10, color=LINK_BLUE)
                elif col_i == 21:
                    c.fill = PatternFill("solid", fgColor=zebra_bg)
                    c.font = Font(name=FONT_FAMILY, size=10, bold=True, color="065F46")
                elif col_i == 22 and item["portfolio_url"]:
                    c.fill = PatternFill("solid", fgColor=zebra_bg)
                    c.font = Font(name=FONT_FAMILY, size=10, color=LINK_BLUE, underline="single")
                    c.hyperlink = item["portfolio_url"]
                else:
                    c.fill = PatternFill("solid", fgColor=zebra_bg)
                    c.font = Font(name=FONT_FAMILY, size=10, color=TEXT_MUTED if col_i in (2, 3) else TEXT_MAIN)

            ws.row_dimensions[row_idx].height = _calc_row_height(row_vals, _DIRECTION_HEADERS, min_height=32)

        # Pastki jami/o'rtacha qatori
        footer_row = header_row + len(items) + 1
        ws.row_dimensions[footer_row].height = 26
        ws.merge_cells(start_row=footer_row, start_column=1, end_row=footer_row, end_column=4)
        f_lbl = ws.cell(row=footer_row, column=1, value=f"JAMI: {len(items)} ta nomzod (Yangi: {new_cnt}, Suhbat: {acc_cnt}, Rad: {rej_cnt})")
        f_lbl.font = Font(name=FONT_FAMILY, size=10, bold=True, color=NAVY_DARK)
        f_lbl.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        f_sc = ws.cell(row=footer_row, column=5, value=f"{avg_sc}/100")
        f_sc.font = Font(name=FONT_FAMILY, size=10, bold=True, color=theme["accent"])
        f_sc.alignment = Alignment(horizontal="center", vertical="center")
        ws.merge_cells(start_row=footer_row, start_column=6, end_row=footer_row, end_column=total_col)
        f_tail = ws.cell(row=footer_row, column=6, value=f"O'rtacha ball: {avg_sc}/100  |  TOP nomzodlar (80+): {top_sc} ta")
        f_tail.font = Font(name=FONT_FAMILY, size=10, italic=True, color=TEXT_MUTED)
        f_tail.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        _style_merged_row(ws, footer_row, 1, total_col, FOOTER_BG, Border(left=THIN_SIDE, right=THIN_SIDE, top=ACCENT_BOTTOM, bottom=ACCENT_BOTTOM))

        ws.auto_filter.ref = f"A{header_row}:{last_col_letter}{header_row + len(items)}"

    for col_i, (_, width, _) in enumerate(_DIRECTION_HEADERS, 1):
        ws.column_dimensions[get_column_letter(col_i)].width = width

    # Yuqori sarlavhalar (1..4) va chapdagi №..F.I.O (A..F) ustunlari scroll qilganda qotib turadi
    ws.freeze_panes = "G5"


def export_applicants_to_excel(
    applicants: List[Dict[str, Any]],
    filename: str = "nomzodlar.xlsx",
    filter_info: Optional[str] = None,
    include_empty_directions: bool = True,
) -> str:
    """Har bir yo'nalish uchun alohida listli, xronologik (eski -> yangi) va dizaynerlik Excel hisobotini yaratadi."""
    ordered_dirs, grouped = group_and_sort_applicants(
        applicants, include_empty_directions=include_empty_directions
    )
    for d in grouped:
        scored = [score_applicant(x) for x in grouped[d]]
        scored.sort(key=lambda x: (x["sort_ts"], x["id"] or 0))
        grouped[d] = scored

    generated_at = now_tashkent_str(include_time=True)

    wb = openpyxl.Workbook()
    _build_summary_sheet(wb, ordered_dirs, grouped, generated_at, filter_info=filter_info)
    for direction in ordered_dirs:
        _build_direction_sheet(wb, direction, grouped[direction], generated_at)

    filepath = os.path.abspath(filename)
    wb.save(filepath)
    return filepath
