"""Export PDF professionnel des cahiers des charges marketing (ReportLab)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.ai_strategist.schemas import MarketingBrief

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOGO_PATH = PROJECT_ROOT / "assets" / "logo.png"

BRAND_NAVY = colors.HexColor("#18181b")
BRAND_EMERALD = colors.HexColor("#b10036")
BRAND_LIGHT_BG = colors.HexColor("#fdf2f5")
BRAND_BORDER = colors.HexColor("#cbd5e1")
TEXT_DARK = colors.HexColor("#1e293b")
TEXT_MUTED = colors.HexColor("#475569")


def _resolve_times_fonts() -> tuple[str, str, str]:
    """Enregistre Times New Roman TTF si présent sur le système, sinon repli natif PDF."""
    candidates = [
        (
            Path(r"C:\Windows\Fonts\times.ttf"),
            Path(r"C:\Windows\Fonts\timesbd.ttf"),
            Path(r"C:\Windows\Fonts\timesi.ttf"),
        ),
        (
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"),
        ),
    ]
    for regular, bold, italic in candidates:
        if regular.exists() and bold.exists() and italic.exists():
            try:
                if "TimesNR" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("TimesNR", str(regular)))
                    pdfmetrics.registerFont(TTFont("TimesNR-Bold", str(bold)))
                    pdfmetrics.registerFont(TTFont("TimesNR-Italic", str(italic)))
                return "TimesNR", "TimesNR-Bold", "TimesNR-Italic"
            except Exception:
                break
    return "Times-Roman", "Times-Bold", "Times-Italic"


class _NumberedBriefCanvas(canvas.Canvas):
    """Canvas ReportLab à deux passes pour en-tête avec logo et pied de page paginé."""

    def __init__(
        self,
        *args,
        logo_path: Path | None = None,
        doc_subtitle: str = "Primebet Zimbabwe · Marketing Strategy Brief (USD)",
        footer_left: str = "Primebet AI Analytics · DME Systems · Decision Support Only",
        font_regular: str = "Times-Roman",
        font_bold: str = "Times-Bold",
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self.logo_path = logo_path
        self.doc_subtitle = doc_subtitle
        self.footer_left = footer_left
        self.font_regular = font_regular
        self.font_bold = font_bold

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_header_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_header_footer(self, total_pages: int) -> None:
        page_width, page_height = A4
        margin = 2.0 * cm

        # --- En-tête ---
        header_y = page_height - 1.6 * cm
        if self.logo_path and self.logo_path.exists():
            logo_h = 0.85 * cm
            logo_w = logo_h * (183.0 / 73.0)
            self.drawImage(
                str(self.logo_path),
                margin,
                header_y - 0.15 * cm,
                width=logo_w,
                height=logo_h,
                preserveAspectRatio=True,
                mask="auto",
            )

        self.setFont(self.font_bold, 9.5)
        self.setFillColor(BRAND_NAVY)
        self.drawRightString(page_width - margin, header_y + 0.25 * cm, "PRIMEBET AI ANALYTICS")
        self.setFont(self.font_regular, 8.5)
        self.setFillColor(TEXT_MUTED)
        self.drawRightString(page_width - margin, header_y - 0.1 * cm, self.doc_subtitle)

        self.setStrokeColor(BRAND_EMERALD)
        self.setLineWidth(1.0)
        self.line(margin, header_y - 0.32 * cm, page_width - margin, header_y - 0.32 * cm)

        # --- Pied de page ---
        footer_y = 1.35 * cm
        self.setStrokeColor(BRAND_BORDER)
        self.setLineWidth(0.6)
        self.line(margin, footer_y + 0.35 * cm, page_width - margin, footer_y + 0.35 * cm)

        self.setFont(self.font_regular, 8.5)
        self.setFillColor(TEXT_MUTED)
        self.drawString(margin, footer_y, self.footer_left)
        self.drawRightString(
            page_width - margin,
            footer_y,
            f"Page {self._pageNumber} / {total_pages}",
        )


def _build_styles(font_regular: str, font_bold: str, font_italic: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "doc_title": ParagraphStyle(
            "PrimebetDocTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=16,
            leading=24,
            textColor=BRAND_NAVY,
            alignment=TA_LEFT,
            spaceAfter=6,
        ),
        "doc_meta": ParagraphStyle(
            "PrimebetDocMeta",
            parent=base["Normal"],
            fontName=font_italic,
            fontSize=10,
            leading=15,
            textColor=TEXT_MUTED,
            alignment=TA_LEFT,
            spaceAfter=12,
        ),
        "heading_14": ParagraphStyle(
            "PrimebetHeading14",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=14,
            leading=21,  # interligne 1.5
            textColor=BRAND_NAVY,
            alignment=TA_LEFT,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "subheading": ParagraphStyle(
            "PrimebetSubheading",
            parent=base["Heading3"],
            fontName=font_bold,
            fontSize=11.5,
            leading=17.25,  # interligne 1.5
            textColor=BRAND_EMERALD,
            alignment=TA_LEFT,
            spaceBefore=8,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "PrimebetBody",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=11,
            leading=16.5,  # interligne 1.5
            textColor=TEXT_DARK,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
        "bullet": ParagraphStyle(
            "PrimebetBullet",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=11,
            leading=16.5,  # interligne 1.5
            textColor=TEXT_DARK,
            alignment=TA_JUSTIFY,
            leftIndent=14,
            firstLineIndent=-8,
            spaceAfter=4,
        ),
        "table_cell": ParagraphStyle(
            "PrimebetTableCell",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=10,
            leading=15,  # interligne 1.5
            textColor=TEXT_DARK,
            alignment=TA_JUSTIFY,
        ),
        "table_header": ParagraphStyle(
            "PrimebetTableHeader",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=10,
            leading=15,
            textColor=colors.white,
            alignment=TA_LEFT,
        ),
    }


def brief_to_pdf_bytes(
    brief: MarketingBrief,
    meta: dict | None = None,
    logo_path: Path | None = DEFAULT_LOGO_PATH,
) -> bytes:
    """Génère un PDF formaté (logo, Times New Roman, interligne 1.5, justifié, titres 14pt, paginé)."""
    meta = meta or {}
    font_regular, font_bold, font_italic = _resolve_times_fonts()
    styles = _build_styles(font_regular, font_bold, font_italic)

    buffer = BytesIO()
    margin = 2.0 * cm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=2.5 * cm,
        bottomMargin=2.1 * cm,
        title=brief.brief_title,
        author="Primebet AI Analytics",
    )

    story: list = []
    story.append(Paragraph(escape(brief.brief_title), styles["doc_title"]))

    generated_at = str(meta.get("generated_at_utc", ""))[:19].replace("T", " ")
    subtitle = (
        f"Prepared for Mr. Foster · Target: {brief.target_segment} · "
        f"Lever: {brief.recommended_lever}"
    )
    if generated_at:
        subtitle += f" · Generated (UTC): {generated_at}"
    story.append(Paragraph(escape(subtitle), styles["doc_meta"]))

    # Tableau de synthèse exécutive
    summary_rows = [
        [
            Paragraph("Target Segment", styles["table_header"]),
            Paragraph("Campaign Lever", styles["table_header"]),
            Paragraph("Eligible Critical", styles["table_header"]),
            Paragraph("Excluded (RG)", styles["table_header"]),
            Paragraph("Horizon", styles["table_header"]),
        ],
        [
            Paragraph(escape(brief.target_segment), styles["table_cell"]),
            Paragraph(escape(brief.recommended_lever), styles["table_cell"]),
            Paragraph(str(brief.eligible_critical_players), styles["table_cell"]),
            Paragraph(str(brief.responsible_gambling_excluded_count), styles["table_cell"]),
            Paragraph(f"{brief.kpis.target_horizon_days} days", styles["table_cell"]),
        ],
    ]
    summary_table = Table(
        summary_rows,
        colWidths=[5.4 * cm, 2.7 * cm, 3.0 * cm, 3.0 * cm, 2.9 * cm],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
                ("BACKGROUND", (0, 1), (-1, 1), BRAND_LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BRAND_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 0.35 * cm))

    # 1. Objectif
    story.append(Paragraph("1. Campaign Objective", styles["heading_14"]))
    story.append(Paragraph(escape(brief.campaign_objective), styles["body"]))

    # 2. Matchs recommandés
    story.append(Paragraph("2. Featured Matches &amp; Live Odds Angles", styles["heading_14"]))
    for match in brief.featured_matches:
        title_line = f"{match.match_label} ({match.competition})"
        story.append(Paragraph(escape(title_line), styles["subheading"]))
        story.append(
            Paragraph(
                f"• <b>Kickoff (UTC):</b> {escape(match.kickoff_time_utc)}",
                styles["bullet"],
            )
        )
        story.append(
            Paragraph(
                f"• <b>Odds angle:</b> {escape(match.suggested_odds_angle)}",
                styles["bullet"],
            )
        )
        story.append(
            Paragraph(
                f"• <b>Promotion hook:</b> {escape(match.promo_hook)}",
                styles["bullet"],
            )
        )

    # 3 à 6. Sections à puces justifiées (interligne 1.5)
    sections = [
        ("3. Free Bet Mechanics (USD)", brief.free_bet_mechanics),
        ("4. Local Payment Integration (SmilePay)", brief.local_payment_integration),
        ("5. Operational Instructions", brief.operational_instructions),
        ("6. Compliance &amp; Responsible Gambling Guardrails", brief.compliance_guardrails),
    ]
    for heading, items in sections:
        story.append(Paragraph(heading, styles["heading_14"]))
        for item in items:
            story.append(Paragraph(f"• {escape(item)}", styles["bullet"]))

    # 7. KPIs
    story.append(Paragraph("7. Success Metrics &amp; KPIs", styles["heading_14"]))
    story.append(
        Paragraph(
            f"<b>Primary metric:</b> {escape(brief.kpis.primary_metric)} "
            f"(Target horizon: {brief.kpis.target_horizon_days} days).",
            styles["body"],
        )
    )
    for criterion in brief.kpis.success_criteria:
        story.append(Paragraph(f"• {escape(criterion)}", styles["bullet"]))

    model_used = meta.get("model_used", "gemini")
    footer_text = f"Primebet AI Analytics · DME Systems · Model: {model_used} · Decision Support Only"

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedBriefCanvas(
            *args,
            logo_path=logo_path,
            footer_left=footer_text,
            font_regular=font_regular,
            font_bold=font_bold,
            **kwargs,
        ),
    )
    return buffer.getvalue()


def export_brief_to_pdf(
    brief: MarketingBrief,
    output_path: Path,
    meta: dict | None = None,
    logo_path: Path | None = DEFAULT_LOGO_PATH,
) -> Path:
    """Écrit le PDF généré sur disque et retourne le chemin créé."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_bytes = brief_to_pdf_bytes(brief=brief, meta=meta, logo_path=logo_path)
    output_path.write_bytes(pdf_bytes)
    return output_path
