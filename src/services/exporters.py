from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, List, Tuple

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors

from src.utils.time import format_time_range


def _iter_lang_sections(summary: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    if "meta" not in summary:
        return [("it", summary)]
    ordering = summary.get("meta", {}).get("ordering", ["it"])
    sections = []
    for lang in ordering:
        if lang in summary:
            sections.append((lang, summary[lang]))
    return sections


def export_docx(summary: Dict[str, Any], output_path: Path) -> Path:
    doc = Document()
    doc.add_heading("Sintesi della lezione", level=1)

    for lang, data in _iter_lang_sections(summary):
        heading = "Parte in Italiano" if lang == "it" else "English Part"
        doc.add_heading(heading, level=2)

        doc.add_heading(data.get("title", "Lezione"), level=3)
        doc.add_heading("Schema", level=4)
        for item in data.get("outline", []):
            doc.add_paragraph(item, style="List Bullet")

        doc.add_heading("Punti chiave", level=4)
        for item in data.get("key_points", []):
            doc.add_paragraph(item, style="List Bullet")

        doc.add_heading("Definizioni", level=4)
        for d in data.get("definitions", []):
            doc.add_paragraph(f"{d.get('term')}: {d.get('definition')}")

        for table in data.get("tables", []):
            doc.add_heading(table.get("caption", "Tabella"), level=4)
            headers = table.get("headers", [])
            rows = table.get("rows", [])
            if headers:
                doc_table = doc.add_table(rows=1, cols=len(headers))
                for i, h in enumerate(headers):
                    doc_table.rows[0].cells[i].text = h
                for row in rows:
                    cells = doc_table.add_row().cells
                    for i, cell in enumerate(cells):
                        cell.text = str(row[i]) if i < len(row) else ""

        doc.add_heading("Domande", level=4)
        for q in data.get("questions", []):
            doc.add_paragraph(q, style="List Bullet")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    return output_path


def export_pdf(summary: Dict[str, Any], output_path: Path) -> Path:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCustom",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
    )
    heading_style = ParagraphStyle(
        "HeadingCustom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
    )
    body_style = ParagraphStyle(
        "BodyCustom",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=11,
        leading=14,
    )
    story: List = []

    story.append(Paragraph("Sintesi della lezione", title_style))
    story.append(Spacer(1, 12))

    def add_section(title: str, items: List[str]) -> None:
        story.append(Paragraph(title, heading_style))
        for item in items:
            story.append(Paragraph(f"- {item}", body_style))
        story.append(Spacer(1, 12))

    for lang, data in _iter_lang_sections(summary):
        heading = "Parte in Italiano" if lang == "it" else "English Part"
        story.append(Paragraph(heading, heading_style))
        story.append(Paragraph(data.get("title", "Lezione"), body_style))
        story.append(Spacer(1, 8))

        add_section("Schema", data.get("outline", []))
        add_section("Punti chiave", data.get("key_points", []))

        story.append(Paragraph("Definizioni", heading_style))
        for d in data.get("definitions", []):
            story.append(Paragraph(f"<b>{d.get('term')}</b>: {d.get('definition')}", body_style))
        story.append(Spacer(1, 12))

        for table in data.get("tables", []):
            story.append(Paragraph(table.get("caption", "Tabella"), heading_style))
            headers = table.get("headers", [])
            rows = table.get("rows", [])
            data_table = [headers] + rows if headers else rows
            if data_table:
                tbl = Table(data_table)
                tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ]
                    )
                )
                story.append(tbl)
                story.append(Spacer(1, 12))

        add_section("Domande", data.get("questions", []))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4)
    doc.build(story)
    return output_path


def export_business_docx(business: Dict[str, Any], output_path: Path) -> Path:
    doc = Document()
    doc.add_heading("Business English - Lezione", level=1)

    italian_summary = business.get("italian_summary", {})
    doc.add_heading("Spiegazioni (riassunto)", level=2)
    doc.add_heading(italian_summary.get("title", "Lezione"), level=3)
    doc.add_heading("Schema", level=4)
    for item in italian_summary.get("outline", []):
        doc.add_paragraph(item, style="List Bullet")
    doc.add_heading("Punti chiave", level=4)
    for item in italian_summary.get("key_points", []):
        doc.add_paragraph(item, style="List Bullet")
    doc.add_heading("Definizioni", level=4)
    for d in italian_summary.get("definitions", []):
        doc.add_paragraph(f"{d.get('term')}: {d.get('definition')}")
    doc.add_heading("Domande", level=4)
    for q in italian_summary.get("questions", []):
        doc.add_paragraph(q, style="List Bullet")

    doc.add_heading("English (verbatim)", level=2)
    english_with_time = business.get("english_full_list_with_time", [])
    if english_with_time:
        for item in english_with_time:
            label = format_time_range(item.get("start", 0.0), item.get("end", 0.0))
            doc.add_paragraph(f"[{label}] {item.get('text', '')}", style="List Number")
    else:
        for text in business.get("english_full_list", []):
            doc.add_paragraph(text, style="List Number")

    doc.add_heading("Traduzioni (EN → IT)", level=2)
    pairs = business.get("translation_pairs", [])
    if pairs:
        table = doc.add_table(rows=1, cols=4)
        table.rows[0].cells[0].text = "EN time"
        table.rows[0].cells[1].text = "English"
        table.rows[0].cells[2].text = "IT time"
        table.rows[0].cells[3].text = "Italiano"
        for pair in pairs:
            row = table.add_row().cells
            row[0].text = format_time_range(pair.get("en_start", 0.0), pair.get("en_end", 0.0))
            row[1].text = pair.get("english", "")
            row[2].text = format_time_range(pair.get("it_start", 0.0), pair.get("it_end", 0.0))
            row[3].text = pair.get("italian", "")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    return output_path


def export_business_pdf(business: Dict[str, Any], output_path: Path) -> Path:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCustom",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
    )
    heading_style = ParagraphStyle(
        "HeadingCustom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
    )
    body_style = ParagraphStyle(
        "BodyCustom",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=11,
        leading=14,
    )
    story: List = []
    story.append(Paragraph("Business English - Lezione", title_style))
    story.append(Spacer(1, 12))

    italian_summary = business.get("italian_summary", {})
    story.append(Paragraph("Spiegazioni (riassunto)", heading_style))
    story.append(Paragraph(italian_summary.get("title", "Lezione"), body_style))
    story.append(Spacer(1, 8))

    def add_section(title: str, items: List[str]) -> None:
        story.append(Paragraph(title, heading_style))
        for item in items:
            story.append(Paragraph(f"- {item}", body_style))
        story.append(Spacer(1, 12))

    add_section("Schema", italian_summary.get("outline", []))
    add_section("Punti chiave", italian_summary.get("key_points", []))

    story.append(Paragraph("Definizioni", heading_style))
    for d in italian_summary.get("definitions", []):
        story.append(Paragraph(f"<b>{d.get('term')}</b>: {d.get('definition')}", body_style))
    story.append(Spacer(1, 12))

    add_section("Domande", italian_summary.get("questions", []))

    story.append(Paragraph("English (verbatim)", heading_style))
    for idx, text in enumerate(business.get("english_full_list_with_time", []), start=1):
        label = format_time_range(text.get("start", 0.0), text.get("end", 0.0))
        story.append(Paragraph(f"{idx}. [{label}] {text.get('text', '')}", body_style))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Traduzioni (EN → IT)", heading_style))
    pairs = business.get("translation_pairs", [])
    if pairs:
        data = [["EN time", "English", "IT time", "Italiano"]]
        for pair in pairs:
            data.append(
                [
                    format_time_range(pair.get("en_start", 0.0), pair.get("en_end", 0.0)),
                    pair.get("english", ""),
                    format_time_range(pair.get("it_start", 0.0), pair.get("it_end", 0.0)),
                    pair.get("italian", ""),
                ]
            )
        tbl = Table(data)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(tbl)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4)
    doc.build(story)
    return output_path
