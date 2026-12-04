import os
import re
import unicodedata
from typing import Any, Dict, List, Optional, Set
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from utils.analyzer import score_applicant
from utils.normalizer import (
    DIRECTION_THEMES,
    STATUS_META,
    group_and_sort_applicants,
    now_tashkent_str,
)

_FONTS_REGISTERED = False
_SUPPORTED_CODEPOINTS: Optional[Set[int]] = None
FONT_REG = "DejaVuSans"
FONT_BOLD = "DejaVuSans-Bold"
FONT_ITALIC = "DejaVuSans-Oblique"


def _get_supported_codepoints() -> Set[int]:
    global _SUPPORTED_CODEPOINTS
    if _SUPPORTED_CODEPOINTS is not None:
        return _SUPPORTED_CODEPOINTS
    _register_fonts()
    try:
        face = pdfmetrics.getFont(FONT_REG).face
        _SUPPORTED_CODEPOINTS = set(face.charWidths.keys())
    except Exception:
        _SUPPORTED_CODEPOINTS = set()
    return _SUPPORTED_CODEPOINTS


def _sanitize_pdf_text(text: str, fallback: str = "") -> str:
    """DejaVuSans qo'llab-quvvatlamaydigan emoji va g'ayrioddiy belgilarni tozalash (to'rtburchak [] chiqmasligi uchun)."""
    if not text:
        return fallback
    supported = _get_supported_codepoints()
    out: List[str] = []
    dropped_non_emoji = 0

    for ch in str(text):
        cp = ord(ch)
        if cp < 32:
            if ch in "\n\t":
                out.append(" ")
            continue
        # Matematik stil harflarini (masalan: 𝒳/𝑀) oddiy ASCII ga o'girish
        if 0x1D400 <= cp <= 0x1D7FF:
            norm = unicodedata.normalize("NFKD", ch)
            for nch in norm:
                if not supported or ord(nch) in supported:
                    out.append(nch)
            continue
        # Rangli emoji va dingbat diapazonlarini tozalash (PDFda bo'sh quticha bo'lib qolmasligi uchun)
        if (
            0x1F000 <= cp <= 0x1FAFF
            or 0x2600 <= cp <= 0x27BF
            or cp in (0xFE0F, 0x200D, 0x20E3)
        ):
            continue
        if not supported or cp in supported:
            out.append(ch)
        else:
            dropped_non_emoji += 1

    cleaned = re.sub(r"\s+", " ", "".join(out)).strip()
    alnum_count = sum(1 for c in cleaned if c.isalnum())
    if (alnum_count < 1 or dropped_non_emoji >= 2) and fallback:
        return fallback
    return cleaned or fallback


C_NAVY = colors.HexColor("#0F172A")
C_SLATE = colors.HexColor("#1E293B")
C_MUTED = colors.HexColor("#64748B")
C_TEXT = colors.HexColor("#0F172A")
C_BORDER = colors.HexColor("#CBD5E1")
C_DIVIDER = colors.HexColor("#E2E8F0")
C_ZEBRA = colors.HexColor("#F8FAFC")
C_PANEL = colors.HexColor("#F1F5F9")
C_TRACK = colors.HexColor("#E2E8F0")
C_LINK = colors.HexColor("#1D4ED8")
C_MONEY = colors.HexColor("#065F46")
C_DANGER = colors.HexColor("#991B1B")
C_WHITE = colors.white

PAGE_W, PAGE_H = A4  # 595.27 x 841.89 pt
MARGIN_X = 14 * mm
MARGIN_TOP = 16 * mm
MARGIN_BOTTOM = 15 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_X  # ~515.9 pt


def _score_palette(score: int) -> tuple:
    """Ball bo'yicha (bg_hex, fg_hex, bdr_hex) qaytaradi."""
    if score >= 80:
        return ("#D1FAE5", "#065F46", "#6EE7B7")
    if score >= 65:
        return ("#DBEAFE", "#1E40AF", "#93C5FD")
    if score >= 50:
        return ("#FEF3C7", "#92400E", "#FCD34D")
    return ("#FEE2E2", "#991B1B", "#FCA5A5")


def _register_fonts() -> None:
    global _FONTS_REGISTERED, FONT_REG, FONT_BOLD, FONT_ITALIC
    if _FONTS_REGISTERED:
        return

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fonts_dir = os.path.join(base_dir, "assets", "fonts")
    reg_path = os.path.join(fonts_dir, "DejaVuSans.ttf")
    bold_path = os.path.join(fonts_dir, "DejaVuSans-Bold.ttf")
    ital_path = os.path.join(fonts_dir, "DejaVuSans-Oblique.ttf")
    bold_ital_path = os.path.join(fonts_dir, "DejaVuSans-BoldOblique.ttf")

    if os.path.exists(reg_path) and os.path.exists(bold_path):
        pdfmetrics.registerFont(TTFont("DejaVuSans", reg_path))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", bold_path))
        if os.path.exists(ital_path):
            pdfmetrics.registerFont(TTFont("DejaVuSans-Oblique", ital_path))
        else:
            FONT_ITALIC = "DejaVuSans"
        if os.path.exists(bold_ital_path):
            pdfmetrics.registerFont(TTFont("DejaVuSans-BoldOblique", bold_ital_path))
        registerFontFamily(
            "DejaVuSans",
            normal="DejaVuSans",
            bold="DejaVuSans-Bold",
            italic=FONT_ITALIC,
            boldItalic="DejaVuSans-BoldOblique" if os.path.exists(bold_ital_path) else "DejaVuSans-Bold",
        )
        _FONTS_REGISTERED = True
        return

    win_arial = r"C:\Windows\Fonts\arial.ttf"
    win_arial_b = r"C:\Windows\Fonts\arialbd.ttf"
    win_arial_i = r"C:\Windows\Fonts\ariali.ttf"
    if os.path.exists(win_arial) and os.path.exists(win_arial_b):
        pdfmetrics.registerFont(TTFont("DejaVuSans", win_arial))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", win_arial_b))
        if os.path.exists(win_arial_i):
            pdfmetrics.registerFont(TTFont("DejaVuSans-Oblique", win_arial_i))
        else:
            FONT_ITALIC = "DejaVuSans"
        registerFontFamily("DejaVuSans", normal="DejaVuSans", bold="DejaVuSans-Bold", italic=FONT_ITALIC)
        _FONTS_REGISTERED = True


def _make_styles() -> Dict[str, ParagraphStyle]:
    return {
        "hero_title": ParagraphStyle(
            "hero_title", fontName=FONT_BOLD, fontSize=14.5, leading=18.5, textColor=C_WHITE
        ),
        "hero_sub": ParagraphStyle(
            "hero_sub", fontName=FONT_REG, fontSize=8.3, leading=11.5, textColor=colors.HexColor("#E2E8F0")
        ),
        "sec_title": ParagraphStyle(
            "sec_title", fontName=FONT_BOLD, fontSize=10.5, leading=14, textColor=C_NAVY, keepWithNext=True
        ),
        "dir_banner": ParagraphStyle(
            "dir_banner", fontName=FONT_BOLD, fontSize=12.5, leading=16, textColor=C_WHITE
        ),
        "dir_sub": ParagraphStyle(
            "dir_sub", fontName=FONT_REG, fontSize=8.3, leading=11.5, textColor=C_NAVY
        ),
        "th": ParagraphStyle(
            "th", fontName=FONT_BOLD, fontSize=7.1, leading=9.5, textColor=C_WHITE, alignment=TA_CENTER
        ),
        "td": ParagraphStyle(
            "td", fontName=FONT_REG, fontSize=7.2, leading=9.5, textColor=C_TEXT
        ),
        "td_center": ParagraphStyle(
            "td_center", fontName=FONT_REG, fontSize=7.2, leading=9.5, textColor=C_TEXT, alignment=TA_CENTER
        ),
        "td_date": ParagraphStyle(
            "td_date", fontName=FONT_REG, fontSize=6.9, leading=8.8, textColor=C_TEXT, alignment=TA_CENTER
        ),
        "card_title": ParagraphStyle(
            "card_title", fontName=FONT_BOLD, fontSize=10.2, leading=13, textColor=C_NAVY
        ),
        "card_sub": ParagraphStyle(
            "card_sub", fontName=FONT_REG, fontSize=7.5, leading=10, textColor=C_MUTED
        ),
        "card_kv": ParagraphStyle(
            "card_kv", fontName=FONT_REG, fontSize=7.6, leading=10.8, textColor=C_TEXT
        ),
        "card_kv_lbl": ParagraphStyle(
            "card_kv_lbl", fontName=FONT_BOLD, fontSize=7.1, leading=9.8, textColor=C_MUTED
        ),
        "card_subhdr": ParagraphStyle(
            "card_subhdr", fontName=FONT_BOLD, fontSize=7.3, leading=9.5, textColor=C_MUTED
        ),
        "verdict_box": ParagraphStyle(
            "verdict_box", fontName=FONT_REG, fontSize=7.3, leading=10.2, textColor=C_TEXT
        ),
        "badge": ParagraphStyle(
            "badge", fontName=FONT_BOLD, fontSize=6.9, leading=8.8, alignment=TA_CENTER
        ),
        "kpi_label": ParagraphStyle(
            "kpi_label", fontName=FONT_BOLD, fontSize=6.9, leading=8.8, alignment=TA_CENTER
        ),
        "kpi_val": ParagraphStyle(
            "kpi_val", fontName=FONT_BOLD, fontSize=13.5, leading=16.5, alignment=TA_CENTER
        ),
        "empty": ParagraphStyle(
            "empty", fontName=FONT_ITALIC, fontSize=9.5, leading=13, textColor=C_MUTED, alignment=TA_CENTER
        ),
    }


class SkillBarsFlowable(Flowable):
    """Dastur ko'nikmalarini vektor progress-bar ko'rinishida chizuvchi komponent."""

    def __init__(self, skills: List[tuple], accent_hex: str, width: float = 196.0):
        super().__init__()
        self.skills = skills
        self.accent_color = colors.HexColor(f"#{accent_hex}")
        self.width = width
        self.row_h = 20.0
        self.height = max(22.0, len(skills) * self.row_h) if skills else 22.0

    def draw(self):
        c = self.canv
        if not self.skills:
            c.setFont(FONT_ITALIC, 7.8)
            c.setFillColor(C_MUTED)
            c.drawString(0, self.height - 13, "Ko'rsatilmadi")
            return

        y = self.height - 9.5
        bar_w = self.width - 2
        bar_h = 5.2
        for name, pct_int, pct_str in self.skills:
            pct_w = pdfmetrics.stringWidth(pct_str, FONT_BOLD, 7.2)
            max_label_w = bar_w - pct_w - 8
            label = _sanitize_pdf_text(name, fallback=name)
            if pdfmetrics.stringWidth(label, FONT_REG, 7.2) > max_label_w:
                while len(label) > 3 and pdfmetrics.stringWidth(label + "..", FONT_REG, 7.2) > max_label_w:
                    label = label[:-1]
                label = label.rstrip() + ".."
            c.setFont(FONT_REG, 7.2)
            c.setFillColor(C_TEXT)
            c.drawString(0, y, label)

            if pct_int >= 75:
                fill_color = C_MONEY
            elif pct_int >= 50:
                fill_color = self.accent_color
            else:
                fill_color = C_MUTED

            c.setFont(FONT_BOLD, 7.2)
            c.setFillColor(fill_color)
            c.drawRightString(bar_w, y, pct_str)

            track_y = y - 7.2
            c.setFillColor(C_TRACK)
            c.roundRect(0, track_y, bar_w, bar_h, 2.4, stroke=0, fill=1)

            fill_w = bar_w * (max(0, min(100, pct_int)) / 100.0)
            if fill_w > 0:
                c.setFillColor(fill_color)
                c.roundRect(0, track_y, max(4.5, fill_w), bar_h, 2.4, stroke=0, fill=1)

            y -= self.row_h


class NumberedCanvas(canvas.Canvas):
    """Barcha sahifalarga 'Sahifa X / Y' va chiroyli kolontitullar qo'shadi."""

    def __init__(self, *args, generated_at: str = "", doc_subtitle: str = "Nomzodlar bazasi", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []
        self._generated_at = generated_at
        self._doc_subtitle = _sanitize_pdf_text(doc_subtitle, fallback="Nomzodlar bazasi")

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int):
        page_num = self._pageNumber
        self.saveState()

        if page_num > 1:
            self.setStrokeColor(C_BORDER)
            self.setLineWidth(0.5)
            y_top = PAGE_H - 11 * mm
            self.line(MARGIN_X, y_top, PAGE_W - MARGIN_X, y_top)
            self.setFont(FONT_BOLD, 7.5)
            self.setFillColor(C_NAVY)
            self.drawString(MARGIN_X, y_top + 2.5, "LUMARC | HR")
            self.setFont(FONT_REG, 7.5)
            self.setFillColor(C_MUTED)
            self.drawRightString(PAGE_W - MARGIN_X, y_top + 2.5, self._doc_subtitle)

        y_bot = 10 * mm
        self.setStrokeColor(C_BORDER)
        self.setLineWidth(0.5)
        self.line(MARGIN_X, y_bot + 4, PAGE_W - MARGIN_X, y_bot + 4)

        self.setFont(FONT_REG, 7.3)
        self.setFillColor(C_MUTED)
        self.drawString(MARGIN_X, y_bot - 5, f"LUMARC | HR — Sana: {self._generated_at} (Toshkent vaqti)")
        self.setFont(FONT_BOLD, 7.5)
        self.setFillColor(C_NAVY)
        self.drawRightString(PAGE_W - MARGIN_X, y_bot - 5, f"Sahifa {page_num} / {total_pages}")
        self.restoreState()


def _build_cover_story(
    styles: Dict[str, ParagraphStyle],
    ordered_dirs: List[str],
    grouped: Dict[str, List[Dict[str, Any]]],
    generated_at: str,
    filter_info: Optional[str] = None,
) -> List[Any]:
    story: List[Any] = []
    all_items = [item for d in ordered_dirs for item in grouped[d]]
    all_items.sort(key=lambda x: (x["sort_ts"], x["id"] or 0))

    total_cnt = len(all_items)
    new_cnt = sum(1 for x in all_items if x["status"] == "new")
    acc_cnt = sum(1 for x in all_items if x["status"] == "accepted")
    rej_cnt = sum(1 for x in all_items if x["status"] == "rejected")
    avg_all = round(sum(x["analysis"]["score"] for x in all_items) / total_cnt) if total_cnt else 0

    # 1. Hero Banner
    sub_str = f"Tartib: eskilari 1-2 bo'lib, yangilari oxirida  •  Sana: {generated_at}"
    if filter_info:
        sub_str = f"{filter_info}  •  Sana: {generated_at}"
    hero_tbl = Table(
        [
            [Paragraph("LUMARC | HR — NOMZODLAR REZYUME TO'PLAMI", styles["hero_title"])],
            [Paragraph(escape(_sanitize_pdf_text(sub_str)), styles["hero_sub"])],
        ],
        colWidths=[CONTENT_W],
    )
    hero_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), C_NAVY),
            ("BACKGROUND", (0, 1), (-1, 1), C_SLATE),
            ("LINEBELOW", (0, 1), (-1, 1), 2.0, colors.HexColor("#3B82F6")),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, 0), 12),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("TOPPADDING", (0, 1), (-1, 1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
        ])
    )
    story.append(hero_tbl)
    story.append(Spacer(1, 10))

    # 2. 5 ta KPI blok (teng kenglikda, toza kontur bilan)
    kpi_specs = [
        ("JAMI NOMZOD", f"{total_cnt} ta", "#EFF6FF", "#1E3A8A", "#93C5FD"),
        ("YANGI ARIZA", f"{new_cnt} ta", "#FEF3C7", "#92400E", "#FCD34D"),
        ("SUHBATGA", f"{acc_cnt} ta", "#D1FAE5", "#065F46", "#6EE7B7"),
        ("RAD ETILGAN", f"{rej_cnt} ta", "#FEE2E2", "#991B1B", "#FCA5A5"),
        ("O'RTACHA BALL", f"{avg_all}/100", "#F3E8FF", "#5B21B6", "#C4B5FD"),
    ]
    gap = 5.5
    box_w = (CONTENT_W - 4 * gap) / 5.0
    kpi_row = []
    for label, val, bg, fg, bdr in kpi_specs:
        lbl_p = Paragraph(f"<font color='{fg}'>{escape(label)}</font>", styles["kpi_label"])
        val_p = Paragraph(f"<font color='{fg}'>{escape(val)}</font>", styles["kpi_val"])
        box = Table([[lbl_p], [val_p]], colWidths=[box_w])
        box.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor(bdr)),
                ("LINEABOVE", (0, 0), (-1, 0), 2.5, colors.HexColor(fg)),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
            ])
        )
        kpi_row.append(box)

    kpi_grid = Table(
        [[kpi_row[0], "", kpi_row[1], "", kpi_row[2], "", kpi_row[3], "", kpi_row[4]]],
        colWidths=[box_w, gap, box_w, gap, box_w, gap, box_w, gap, box_w],
    )
    kpi_grid.setStyle(
        TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    story.append(kpi_grid)
    story.append(Spacer(1, 14))

    # 3. Yo'nalishlar bo'yicha taqsimot va TOP tavsiyalar
    story.append(Paragraph("Yo'nalishlar bo'yicha taqsimot va TOP tavsiyalar", styles["sec_title"]))
    story.append(Spacer(1, 5))

    dir_col_w = [78, 34, 34, 46, 36, 48, CONTENT_W - 276]
    dir_rows = [[
        Paragraph("Yo'nalish", styles["th"]),
        Paragraph("Jami", styles["th"]),
        Paragraph("Yangi", styles["th"]),
        Paragraph("Suhbatga", styles["th"]),
        Paragraph("Rad", styles["th"]),
        Paragraph("O'rtacha", styles["th"]),
        Paragraph("Eng zo'r nomzod (Bot tavsiyasi)", styles["th"]),
    ]]
    dir_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), C_SLATE),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    for r_i, d in enumerate(ordered_dirs, start=1):
        items = grouped[d]
        theme = DIRECTION_THEMES.get(d, DIRECTION_THEMES["Boshqa"])
        d_new = sum(1 for x in items if x["status"] == "new")
        d_acc = sum(1 for x in items if x["status"] == "accepted")
        d_rej = sum(1 for x in items if x["status"] == "rejected")
        d_avg = round(sum(x["analysis"]["score"] for x in items) / len(items)) if items else 0
        if items:
            best = max(items, key=lambda x: (x["analysis"]["score"], x["analysis"]["avg_skill_pct"], x["sort_ts"]))
            b_name = _sanitize_pdf_text(best["full_name"], fallback=best["username_display"])
            best_html = f"<b>#{best['id']} {escape(b_name)}</b> ({best['analysis']['score']}/100) — {escape(_sanitize_pdf_text(best['expected_salary']))}"
            avg_html = f"<b>{d_avg}/100</b>"
        else:
            best_html = "<font color='#64748B'>Nomzod yo'q</font>"
            avg_html = "<font color='#64748B'>—</font>"

        dir_rows.append([
            Paragraph(f"<font color='#{theme['accent']}'><b>{escape(d)}</b></font>", styles["td"]),
            Paragraph(f"<b>{len(items)} ta</b>", styles["td_center"]),
            Paragraph(str(d_new), styles["td_center"]),
            Paragraph(str(d_acc), styles["td_center"]),
            Paragraph(str(d_rej), styles["td_center"]),
            Paragraph(avg_html, styles["td_center"]),
            Paragraph(best_html, styles["td"]),
        ])
        dir_styles.append(("BACKGROUND", (0, r_i), (0, r_i), colors.HexColor(f"#{theme['light']}")))
        if r_i % 2 == 0:
            dir_styles.append(("BACKGROUND", (1, r_i), (-1, r_i), C_ZEBRA))

    dir_tbl = Table(dir_rows, colWidths=dir_col_w, repeatRows=1)
    dir_tbl.setStyle(TableStyle(dir_styles))
    story.append(dir_tbl)
    story.append(Spacer(1, 14))

    # 4. Barcha nomzodlar qisqacha katalogi
    story.append(Paragraph("Barcha nomzodlar — qisqacha ro'yxat (eski -> yangi)", styles["sec_title"]))
    story.append(Spacer(1, 5))

    ov_widths = [20, 26, 55, 108, 66, 82, 62, 30, CONTENT_W - 449]
    ov_rows = [[
        Paragraph("№", styles["th"]),
        Paragraph("ID", styles["th"]),
        Paragraph("Sana", styles["th"]),
        Paragraph("F.I.O", styles["th"]),
        Paragraph("Yo'nalish", styles["th"]),
        Paragraph("Telefon", styles["th"]),
        Paragraph("Maosh", styles["th"]),
        Paragraph("Ball", styles["th"]),
        Paragraph("Holat", styles["th"]),
    ]]
    ov_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), C_NAVY),
        ("GRID", (0, 0), (-1, -1), 0.45, C_BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
    ]
    for idx, item in enumerate(all_items, start=1):
        st = STATUS_META[item["status"]]
        a = item["analysis"]
        is_missing_ph = item["phone_display"].startswith("Raqam yo'q") or item["phone_display"] == "Kiritilmagan"
        ph_color = "#991B1B" if is_missing_ph else "#0F172A"
        safe_name = _sanitize_pdf_text(item["full_name"], fallback=item["username_display"])
        if len(safe_name) > 28:
            safe_name = safe_name[:26].rstrip() + ".."
        _, sc_fg, _ = _score_palette(a["score"])

        # Sana + soatni ikki toza qatorga ajratamiz (sinmasligi uchun)
        dt_parts = item["created_at_display"].split()
        if len(dt_parts) == 2:
            dt_html = f"<b>{escape(dt_parts[0])}</b><br/><font size='6.0' color='#64748B'>{escape(dt_parts[1])}</font>"
        else:
            dt_html = escape(item["created_at_display"])

        ov_rows.append([
            Paragraph(f"<b>{idx}</b>", styles["td_center"]),
            Paragraph(f"#{item['id']}", styles["td_center"]),
            Paragraph(dt_html, styles["td_date"]),
            Paragraph(f"<b>{escape(safe_name)}</b>", styles["td"]),
            Paragraph(escape(_sanitize_pdf_text(item["direction"])), styles["td_center"]),
            Paragraph(f"<font color='{ph_color}'>{escape(_sanitize_pdf_text(item['phone_display']))}</font>", styles["td_center"]),
            Paragraph(escape(_sanitize_pdf_text(item["expected_salary"])), styles["td_center"]),
            Paragraph(f"<font color='{sc_fg}'><b>{a['score']}</b></font>", styles["td_center"]),
            Paragraph(f"<font color='#{st['font']}'><b>{escape(st['label'])}</b></font>", styles["td_center"]),
        ])
        if idx % 2 == 0:
            ov_styles.append(("BACKGROUND", (0, idx), (-2, idx), C_ZEBRA))
        ov_styles.append(("BACKGROUND", (-1, idx), (-1, idx), colors.HexColor(f"#{st['fill']}")))

    ov_tbl = Table(ov_rows, colWidths=ov_widths, repeatRows=1)
    ov_tbl.setStyle(TableStyle(ov_styles))
    story.append(ov_tbl)
    return story


def _build_candidate_card(
    item: Dict[str, Any],
    order_num: int,
    direction: str,
    styles: Dict[str, ParagraphStyle],
) -> KeepTogether:
    theme = DIRECTION_THEMES.get(direction, DIRECTION_THEMES["Boshqa"])
    st = STATUS_META[item["status"]]
    accent_c = colors.HexColor(f"#{theme['accent']}")
    light_c = colors.HexColor(f"#{theme['light']}")
    border_c = colors.HexColor(f"#{theme['border']}")

    a = item.get("analysis") or score_applicant(item)["analysis"]
    safe_full_name = _sanitize_pdf_text(item["full_name"], fallback=item["username_display"])
    safe_username = _sanitize_pdf_text(item["username_display"])
    sc_bg, sc_fg, sc_bdr = _score_palette(a["score"])

    # 1. Kartochka yuqori sarlavha paneli (tartib raqami + ism + sana + ball pill + holat pill)
    title_block = Paragraph(
        f"<font color='#{theme['accent']}'><b>№ {order_num}</b></font>  "
        f"<b>{escape(safe_full_name)}</b><br/>"
        f"<font size='7.3' color='#64748B'>Anketa #{item['id']}  •  {escape(safe_username)}  •  "
        f"Sana: <b>{escape(item['created_at_display'])}</b></font>",
        styles["card_title"],
    )

    score_pill = Table(
        [[Paragraph(f"<font color='{sc_fg}'><b>{a['score']}/100</b></font>", styles["badge"])]],
        colWidths=[48],
    )
    score_pill.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(sc_bg)),
            ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor(sc_bdr)),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ])
    )

    status_pill = Table(
        [[Paragraph(f"<font color='#{st['font']}'>{escape(st['label'].upper())}</font>", styles["badge"])]],
        colWidths=[84],
    )
    status_pill.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(f"#{st['fill']}")),
            ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor(f"#{st['border']}")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ])
    )

    hdr_tbl = Table(
        [[title_block, score_pill, status_pill]],
        colWidths=[CONTENT_W - 144, 52, 92],
    )
    hdr_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), light_c),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (0, 0), 10),
            ("RIGHTPADDING", (0, 0), (0, 0), 4),
            ("LEFTPADDING", (1, 0), (1, 0), 2),
            ("RIGHTPADDING", (1, 0), (1, 0), 2),
            ("LEFTPADDING", (2, 0), (2, 0), 2),
            ("RIGHTPADDING", (2, 0), (2, 0), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (0, 0), (-1, -1), 0.8, border_c),
        ])
    )

    # 2. Chap ustun: Mantiqan ajratilgan ma'lumotlar jadvali (mini dividerlar bilan)
    is_missing_ph = item["phone_display"].startswith("Raqam yo'q") or item["phone_display"] == "Kiritilmagan"
    ph_color = "#991B1B" if is_missing_ph else "#0F172A"
    port_clean = _sanitize_pdf_text(item["portfolio_display"], fallback="Kiritilmadi")
    if len(port_clean) > 200:
        port_clean = port_clean[:195].rstrip() + "... (to'liq matn Excelda)"
    port_text = escape(port_clean)
    if item["portfolio_url"]:
        url_esc = escape(item["portfolio_url"])
        port_html = f"<link href='{url_esc}' color='#1D4ED8'><u>{port_text}</u></link>"
    else:
        port_html = port_text

    left_col_w = 290.0
    right_col_w = CONTENT_W - left_col_w

    kv_rows = [
        [Paragraph(
            f"<b>Telefon:</b> <font color='{ph_color}'><b>{escape(_sanitize_pdf_text(item['phone_display']))}</b></font>  •  "
            f"<b>Yoshi:</b> {escape(_sanitize_pdf_text(item['age_range']))}",
            styles["card_kv"],
        )],
        [Paragraph(
            f"<b>Hudud:</b> {escape(_sanitize_pdf_text(item['region']))} ({escape(_sanitize_pdf_text(item['housing']))})",
            styles["card_kv"],
        )],
        [Paragraph(
            f"<b>Ma'lumot:</b> {escape(_sanitize_pdf_text(item['education']))}  •  "
            f"<b>Tajriba:</b> {escape(_sanitize_pdf_text(item['experience']))}",
            styles["card_kv"],
        )],
        [Paragraph(
            f"<b>Tillar:</b> Rus ({escape(_sanitize_pdf_text(item['russian_level']))})  |  "
            f"Ingliz ({escape(_sanitize_pdf_text(item['english_level']))})",
            styles["card_kv"],
        )],
        [Paragraph(
            f"<b>Texnika:</b> {escape(_sanitize_pdf_text(item['device']))}  •  "
            f"<b>Haydovchi:</b> {escape(_sanitize_pdf_text(item['driving']))}",
            styles["card_kv"],
        )],
        [Paragraph(
            f"<b>Safar / Qo'shimcha:</b> {escape(_sanitize_pdf_text(item['trip_ready']))}  |  "
            f"{escape(_sanitize_pdf_text(item['overtime_ready']))}",
            styles["card_kv"],
        )],
        [Paragraph(
            f"<b>Kutilayotgan maosh:</b> <font color='#065F46'><b>{escape(_sanitize_pdf_text(item['expected_salary']))}</b></font>",
            styles["card_kv"],
        )],
        [Paragraph(f"<b>Portfolio:</b> {port_html}", styles["card_kv"])],
    ]
    left_tbl = Table(kv_rows, colWidths=[left_col_w - 18])
    left_tbl.setStyle(
        TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2.8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
            ("LINEBELOW", (0, 0), (-1, -2), 0.4, C_DIVIDER),
        ])
    )

    # 3. O'ng ustun: Dasturlar progress-bari + Ixcham Bot Tahlili callout qutisi
    skills_hdr = Paragraph("DASTURLAR VA KO'NIKMALAR", styles["card_subhdr"])
    skills_bars = SkillBarsFlowable(item["programs_list"], theme["accent"], width=right_col_w - 20)

    pros_clean = _sanitize_pdf_text(", ".join(a["pros"][:2]), fallback="—")
    cons_clean = _sanitize_pdf_text(", ".join(a["cons"][:2]), fallback="Yo'q") if a["cons"] else "Yo'q"
    verdict_clean = _sanitize_pdf_text(a["verdict"])
    tier_clean = _sanitize_pdf_text(a["tier_label"])

    verdict_box = Table(
        [[Paragraph(
            f"<font color='{sc_fg}'><b>BOT TAVSIYASI ({escape(tier_clean)})</b></font><br/>"
            f"<b>+ Kuchli:</b> {escape(pros_clean)}<br/>"
            f"<b>- Kamchilik:</b> {escape(cons_clean)}<br/>"
            f"<i>{escape(verdict_clean)}</i>",
            styles["verdict_box"],
        )]],
        colWidths=[right_col_w - 18],
    )
    verdict_box.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), C_PANEL),
            ("LINEBEFORE", (0, 0), (0, -1), 2.4, colors.HexColor(sc_fg)),
            ("BOX", (0, 0), (-1, -1), 0.5, C_BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )

    right_inner = Table(
        [[skills_hdr], [skills_bars], [Spacer(1, 5)], [verdict_box]],
        colWidths=[right_col_w - 16],
    )
    right_inner.setStyle(
        TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 0),
        ])
    )

    body_tbl = Table([[left_tbl, right_inner]], colWidths=[left_col_w, right_col_w])
    body_tbl.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (0, 0), 10),
            ("RIGHTPADDING", (0, 0), (0, 0), 8),
            ("LEFTPADDING", (1, 0), (1, 0), 8),
            ("RIGHTPADDING", (1, 0), (1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LINEBEFORE", (1, 0), (1, 0), 0.6, C_BORDER),
        ])
    )

    card_shell = Table([[hdr_tbl], [body_tbl]], colWidths=[CONTENT_W])
    card_shell.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.85, border_c),
            ("LINEBEFORE", (0, 0), (0, -1), 3.2, accent_c),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    return KeepTogether([card_shell, Spacer(1, 10)])


def _build_direction_section(
    direction: str,
    items: List[Dict[str, Any]],
    styles: Dict[str, ParagraphStyle],
) -> List[Any]:
    story: List[Any] = [PageBreak()]
    theme = DIRECTION_THEMES.get(direction, DIRECTION_THEMES["Boshqa"])
    accent_c = colors.HexColor(f"#{theme['accent']}")
    light_c = colors.HexColor(f"#{theme['light']}")
    border_c = colors.HexColor(f"#{theme['border']}")

    new_cnt = sum(1 for x in items if x["status"] == "new")
    acc_cnt = sum(1 for x in items if x["status"] == "accepted")
    rej_cnt = sum(1 for x in items if x["status"] == "rejected")
    avg_sc = round(sum(x["analysis"]["score"] for x in items) / len(items)) if items else 0

    banner_tbl = Table(
        [
            [Paragraph(f"YO'NALISH: {escape(direction.upper())}", styles["dir_banner"])],
            [
                Paragraph(
                    f"Jami nomzodlar: <b>{len(items)} ta</b>   •   "
                    f"Yangi: <b>{new_cnt}</b>   •   "
                    f"Suhbatga: <b>{acc_cnt}</b>   •   "
                    f"Rad: <b>{rej_cnt}</b>   •   "
                    f"O'rtacha ball: <b>{avg_sc}/100</b>",
                    styles["dir_sub"],
                )
            ],
        ],
        colWidths=[CONTENT_W],
    )
    banner_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), accent_c),
            ("BACKGROUND", (0, 1), (-1, 1), light_c),
            ("BOX", (0, 0), (-1, -1), 0.8, border_c),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
            ("TOPPADDING", (0, 1), (-1, 1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
        ])
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 10))

    if not items:
        empty_tbl = Table(
            [[Paragraph(f"Hozircha «{escape(direction)}» yo'nalishi bo'yicha nomzodlar mavjud emas.", styles["empty"])]],
            colWidths=[CONTENT_W],
        )
        empty_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), C_ZEBRA),
                ("BOX", (0, 0), (-1, -1), 0.6, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 18),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
            ])
        )
        story.append(empty_tbl)
        return story

    for idx, item in enumerate(items, start=1):
        story.append(_build_candidate_card(item, idx, direction, styles))
    return story


def export_applicants_to_pdf(
    applicants: List[Dict[str, Any]],
    filename: str = "nomzodlar_bazasi.pdf",
    filter_info: Optional[str] = None,
    include_empty_directions: bool = True,
) -> str:
    """Barcha nomzodlarni yo'nalishlar bo'yicha tartiblangan dizaynerlik PDF hujjatiga chiqaradi."""
    _register_fonts()
    styles = _make_styles()
    ordered_dirs, grouped = group_and_sort_applicants(
        applicants, include_empty_directions=include_empty_directions
    )
    for d in grouped:
        scored = [score_applicant(x) for x in grouped[d]]
        scored.sort(key=lambda x: (x["sort_ts"], x["id"] or 0))
        grouped[d] = scored
    generated_at = now_tashkent_str(include_time=True)

    filepath = os.path.abspath(filename)
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title="LUMARC HR - Nomzodlar Rezyume To'plami",
        author="LUMARC HR Bot",
    )

    story = _build_cover_story(styles, ordered_dirs, grouped, generated_at, filter_info=filter_info)
    for direction in ordered_dirs:
        story.extend(_build_direction_section(direction, grouped[direction], styles))

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: NumberedCanvas(
            *args, generated_at=generated_at, doc_subtitle="Nomzodlar rezyume to'plami", **kwargs
        ),
    )
    return filepath


def export_single_applicant_pdf(applicant: Dict[str, Any], filename: str = "rezyume.pdf") -> str:
    """Bitta nomzod uchun 1 sahifalik toza dizaynerlik PDF rezyume yaratadi."""
    _register_fonts()
    styles = _make_styles()
    item = score_applicant(applicant)
    generated_at = now_tashkent_str(include_time=True)
    direction = item["direction"]
    theme = DIRECTION_THEMES.get(direction, DIRECTION_THEMES["Boshqa"])

    filepath = os.path.abspath(filename)
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=f"Rezyume - {item['full_name']}",
        author="LUMARC HR Bot",
    )

    hero_tbl = Table(
        [
            [Paragraph(f"LUMARC | HR — NOMZOD REZYUMESI #{item['id']}", styles["hero_title"])],
            [Paragraph(f"Yo'nalish: {escape(direction)}  •  To'ldirilgan sanasi: {escape(item['created_at_display'])}", styles["hero_sub"])],
        ],
        colWidths=[CONTENT_W],
    )
    hero_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(f"#{theme['accent']}")),
            ("BACKGROUND", (0, 1), (-1, 1), C_SLATE),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, 0), 12),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("TOPPADDING", (0, 1), (-1, 1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
        ])
    )

    story = [
        hero_tbl,
        Spacer(1, 12),
        _build_candidate_card(item, 1, direction, styles),
    ]
    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: NumberedCanvas(
            *args, generated_at=generated_at, doc_subtitle=f"Rezyume #{item['id']} — {item['full_name']}", **kwargs
        ),
    )
    return filepath
