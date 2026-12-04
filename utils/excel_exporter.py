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
BORDER_LIGHT = "CBD5E1"
BORDER_MED = "94A3B8"
ZEBRA_ALT = "F8FAFC"
WHITE = "FFFFFF"
TEXT_MAIN = "0F172A"
TEXT_MUTED = "64748B"
LINK_BLUE = "1D4ED8"

THIN_SIDE = Side(style="thin", color=BORDER_LIGHT)
MED_SIDE = Side(style="medium", color=NAVY_DARK)
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

_DIRECTION_HEADERS = [
    ("№", 6, "center"),
    ("ID", 8, "center"),
    ("To'ldirilgan sanasi", 20, "center"),
    ("Holat", 21, "center"),
    ("Ball", 12, "center"),
    ("F.I.O", 28, "left"),
    ("Telefon", 25, "center"),
    ("Telegram", 23, "center"),
    ("Dasturlar va darajasi", 42, "left"),
    ("Ish tajribasi", 24, "left"),
    ("Ma'lumoti", 33, "left"),
    ("Yoshi", 16, "center"),
    ("Hudud", 24, "left"),
    ("Yashash joyi", 18, "center"),
    ("Rus tili", 16, "center"),
    ("Ingliz tili", 16, "center"),
    ("Kompyuter", 26, "left"),
    ("Haydovchilik", 35, "left"),
    ("Komandirovka", 27, "left"),
    ("Qo'shimcha ish", 28, "left"),
    ("Kutilayotgan maosh", 23, "center"),
    ("Portfolio / Rezyume", 48, "left"),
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
    compact = "\n".join(ln for ln in lines if ln)
    return compact


def _calc_row_height(values: List[Any], col_specs: List[tuple], min_height: int = 28) -> int:
    max_lines = 1
    for val, (_, width, align_dir) in zip(values, col_specs):
        text = str(val or "")
        if not text:
            continue
        # indent=1 chapdan 2-3 belgi joy egallaydi, shuni hisobga olamiz
        pad = 5 if align_dir == "left" else 3
        effective_w = max(8, width - pad)
        total_lines = 0
        for line in text.split("\n"):
            total_lines += max(1, math.ceil(len(line) / effective_w))
        if total_lines > max_lines:
            max_lines = total_lines
    return min(408, max(min_height, max_lines * 15 + 12))


def _apply_print_setup(ws, landscape: bool = True) -> None:
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE if landscape else ws.ORIENTATION_PORTRAIT
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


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
    _apply_print_setup(ws, landscape=True)

    overview_cols = [
        ("№", 6, "center"),
        ("ID", 8, "center"),
        ("To'ldirilgan sanasi", 20, "center"),
        ("Yo'nalish", 18, "center"),
        ("Holat", 21, "center"),
        ("Ball", 14, "center"),
        ("F.I.O", 28, "left"),
        ("Telefon", 24, "center"),
        ("Telegram", 22, "center"),
        ("Ish tajribasi", 23, "left"),
        ("Kutilayotgan maosh", 23, "center"),
        ("Portfolio / Rezyume", 46, "left"),
    ]
    total_cols = len(overview_cols)  # 12 (A..L)

    all_items = [item for d in ordered_dirs for item in grouped[d]]
    all_items.sort(key=lambda x: (x["sort_ts"], x["id"] or 0))

    total_cnt = len(all_items)
    new_cnt = sum(1 for x in all_items if x["status"] == "new")
    acc_cnt = sum(1 for x in all_items if x["status"] == "accepted")
    rej_cnt = sum(1 for x in all_items if x["status"] == "rejected")

    # 1. Yuqori sarlavha banneri (A1:L2)
    ws.merge_cells("A1:L1")
    title_cell = ws["A1"]
    title_cell.value = "LUMARC | HR — NOMZODLAR BAZASI VA REZYUMELAR HISOBOTI"
    title_cell.font = Font(name=FONT_FAMILY, size=15, bold=True, color=WHITE)
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 1, 1, total_cols, NAVY_DARK, Border(top=MED_SIDE, left=MED_SIDE, right=MED_SIDE))
    ws.row_dimensions[1].height = 36

    ws.merge_cells("A2:L2")
    sub_cell = ws["A2"]
    extra_filter = f"   |   {filter_info}" if filter_info else ""
    sub_cell.value = f"Shakllantirilgan sana: {generated_at} (Toshkent vaqti){extra_filter}   |   Tartib: Eskilar (1, 2...) -> Yangilar (oxiri)"
    sub_cell.font = Font(name=FONT_FAMILY, size=10, italic=True, color="CBD5E1")
    sub_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 2, 1, total_cols, SLATE_SUB, Border(bottom=MED_SIDE, left=MED_SIDE, right=MED_SIDE))
    ws.row_dimensions[2].height = 24
    ws.row_dimensions[3].height = 10

    # 2. 4 ta teng taqsimlangan KPI kartochkalar (A..C, D..F, G..I, J..L)
    kpi_specs = [
        (1, 3, "JAMI NOMZODLAR", total_cnt, "EFF6FF", "1E3A8A", "93C5FD"),
        (4, 6, "YANGI ARIZALAR", new_cnt, "FEF3C7", "92400E", "FCD34D"),
        (7, 9, "SUHBATGA TAKLIF", acc_cnt, "D1FAE5", "065F46", "6EE7B7"),
        (10, 12, "RAD ETILGANLAR", rej_cnt, "FEE2E2", "991B1B", "FCA5A5"),
    ]
    ws.row_dimensions[4].height = 21
    ws.row_dimensions[5].height = 32
    for col_s, col_e, label, val, bg_hex, fg_hex, bdr_hex in kpi_specs:
        ws.merge_cells(start_row=4, start_column=col_s, end_row=4, end_column=col_e)
        ws.merge_cells(start_row=5, start_column=col_s, end_row=5, end_column=col_e)
        top_c = ws.cell(row=4, column=col_s, value=label)
        top_c.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=fg_hex)
        top_c.alignment = Alignment(horizontal="center", vertical="center")

        val_c = ws.cell(row=5, column=col_s, value=f"{val} ta")
        val_c.font = Font(name=FONT_FAMILY, size=16, bold=True, color=fg_hex)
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

    # 3. Yo'nalishlar bo'yicha taqsimot jadvali (to'liq A..L kenglikda, birlashtirilgan ustunlar bilan)
    ws.merge_cells("A7:L7")
    sec1 = ws["A7"]
    sec1.value = "YO'NALISHLAR BO'YICHA TAQSIMOT VA ENG ZO'R NOMZODLAR (BOT TAVSIYASI)"
    sec1.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_DARK)
    sec1.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[7].height = 24

    # Ustun guruhlari: A:C=Yo'nalish(34), D=Jami(18), E=Yangi(21), F=Suhbatga(14), G=Rad(28), H:K=Eng zo'ri(92), L=List(46)
    dir_col_groups = [
        (1, 3, "Yo'nalish", "left"),
        (4, 4, "Jami", "center"),
        (5, 5, "Yangi", "center"),
        (6, 6, "Suhbatga", "center"),
        (7, 7, "Rad etilgan", "center"),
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
        d_rej = sum(1 for x in items if x["status"] == "rejected")
        sheet_title = _safe_sheet_title(theme["tab_title"] if d in DIRECTION_THEMES else d)

        if items:
            best_item = max(items, key=lambda x: (x["analysis"]["score"], x["analysis"]["avg_skill_pct"], x["sort_ts"]))
            best_str = f"🏆 #{best_item['id']} {best_item['full_name']} ({best_item['analysis']['score']}/100) — {best_item['expected_salary']}"
        else:
            best_str = "Hozircha nomzod yo'q"

        group_vals = [
            (1, 3, d, "left"),
            (4, 4, len(items), "center"),
            (5, 5, d_new, "center"),
            (6, 6, d_acc, "center"),
            (7, 7, d_rej, "center"),
            (8, 11, best_str, "left"),
            (12, 12, "Listni ochish ->", "center"),
        ]
        ws.row_dimensions[row_cursor].height = 26
        for cs, ce, val, align_d in group_vals:
            if ce > cs:
                ws.merge_cells(start_row=row_cursor, start_column=cs, end_row=row_cursor, end_column=ce)
            c = ws.cell(row=row_cursor, column=cs, value=val)
            c.alignment = Alignment(horizontal=align_d, vertical="center", indent=1 if align_d == "left" else 0)

            if cs == 1:
                fill_hex = theme["light"]
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=theme["accent"])
            elif cs == 12:
                fill_hex = WHITE
                c.font = Font(name=FONT_FAMILY, size=10, bold=True, color=LINK_BLUE, underline="single")
                c.hyperlink = f"#'{sheet_title}'!A1"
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

    row_cursor += 1
    ws.row_dimensions[row_cursor - 1].height = 14

    # 4. Barcha nomzodlarning yagona umumiy jadvali (A..L)
    ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=total_cols)
    sec2 = ws.cell(row=row_cursor, column=1, value="BARCHA NOMZODLAR — YAGONA UMUMIY JADVAL (ESKISIDAN YANGISIGA TARTIBLANGAN: 1, 2 ... N)")
    sec2.font = Font(name=FONT_FAMILY, size=11, bold=True, color=NAVY_DARK)
    sec2.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[row_cursor].height = 24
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
                c.font = Font(name=FONT_FAMILY, size=10, color="991B1B" if is_missing else TEXT_MAIN)
            elif col_i == 12 and item["portfolio_url"]:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, color=LINK_BLUE, underline="single")
                c.hyperlink = item["portfolio_url"]
            else:
                c.fill = PatternFill("solid", fgColor=zebra_bg)
                c.font = Font(name=FONT_FAMILY, size=10, color=TEXT_MUTED if col_i in (2, 3) else TEXT_MAIN)
        ws.row_dimensions[row_cursor].height = _calc_row_height(row_vals, overview_cols, min_height=28)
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
    ws.views.sheetView[0].showGridLines = True
    _apply_print_setup(ws, landscape=True)

    total_col = len(_DIRECTION_HEADERS)
    last_col_letter = get_column_letter(total_col)

    # 1. Yuqori Banner (Row 1) + Umumiy hisobotga qaytish havolasi
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_col - 2)
    banner = ws.cell(row=1, column=1, value=f"LUMARC | HR — {direction.upper()} NOMZODLARI")
    banner.font = Font(name=FONT_FAMILY, size=14, bold=True, color=WHITE)
    banner.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    ws.merge_cells(start_row=1, start_column=total_col - 1, end_row=1, end_column=total_col)
    back_cell = ws.cell(row=1, column=total_col - 1, value="<- Umumiy hisobotga qaytish")
    back_cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE, underline="single")
    back_cell.alignment = Alignment(horizontal="center", vertical="center")
    back_cell.hyperlink = "#'Umumiy hisobot'!A1"
    _style_merged_row(ws, 1, 1, total_col, theme["accent"], Border(top=MED_SIDE))
    ws.row_dimensions[1].height = 34

    # 2. Statistik qator (Row 2)
    new_cnt = sum(1 for x in items if x["status"] == "new")
    acc_cnt = sum(1 for x in items if x["status"] == "accepted")
    rej_cnt = sum(1 for x in items if x["status"] == "rejected")
    ws.merge_cells(f"A2:{last_col_letter}2")
    sub = ws["A2"]
    sub.value = (
        f"Jami: {len(items)} ta   |   Yangi: {new_cnt} ta   |   "
        f"Suhbatga taklif: {acc_cnt} ta   |   Rad etilgan: {rej_cnt} ta   |   "
        f"Hisobot sanasi: {generated_at}"
    )
    sub.font = Font(name=FONT_FAMILY, size=10, bold=True, color=theme["accent"])
    sub.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    _style_merged_row(ws, 2, 1, total_col, theme["light"], Border(bottom=THIN_SIDE))
    ws.row_dimensions[2].height = 24

    ws.row_dimensions[3].height = 8

    # 3. Ustun sarlavhalari (Row 4)
    header_row = 4
    ws.row_dimensions[header_row].height = 34
    header_border = Border(
        left=Side(style="thin", color=SLATE_SUB),
        right=Side(style="thin", color=SLATE_SUB),
        top=Side(style="thin", color=SLATE_SUB),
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
        ws.row_dimensions[5].height = 36
    else:
        for idx, item in enumerate(items, 1):
            row_idx = header_row + idx
            st = STATUS_META[item["status"]]
            a = item["analysis"]
            sc_bg, sc_fg = _score_style(a["score"])
            zebra_bg = ZEBRA_ALT if idx % 2 == 0 else WHITE
            port_clean = _compact_excel_text(item["portfolio_display"])
            verdict_str = f"{a['tier_emoji']} {a['tier_label']}\n• {', '.join(a['pros'][:2])}"

            row_vals = [
                idx,
                f"#{item['id']}",
                item["created_at_display"],
                st["excel_text"],
                f"{a['score']}/100",
                item["full_name"],
                item["phone_display"],
                item["username_display"],
                item["programs_display"],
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

            ws.row_dimensions[row_idx].height = _calc_row_height(row_vals, _DIRECTION_HEADERS, min_height=30)

        ws.auto_filter.ref = f"A{header_row}:{last_col_letter}{header_row + len(items)}"

    for col_i, (_, width, _) in enumerate(_DIRECTION_HEADERS, 1):
        ws.column_dimensions[get_column_letter(col_i)].width = width

    ws.freeze_panes = "A5"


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
