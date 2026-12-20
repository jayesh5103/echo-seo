"""Pure-Python OOXML (.xlsx) multi-sheet audit workbook exporter."""

from __future__ import annotations

import io
import zipfile
from typing import Any
from xml.sax.saxutils import escape


def _col_letter(col_idx: int) -> str:
    result = ""
    n = col_idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def _build_sheet_xml(rows: list[list[Any]]) -> str:
    row_xml: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        cells: list[str] = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}" t="n"><v>{val}</v></c>')
            else:
                text = escape(str(val if val is not None else "—"))
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        row_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(row_xml)}</sheetData>'
        "</worksheet>"
    )


def export_audit_xlsx(envelope: dict[str, Any]) -> bytes:
    """Export audit summary, findings, pages, and top priorities as a multi-sheet `.xlsx`."""
    scores = envelope.get("scores") or {}
    summary_rows: list[list[Any]] = [
        ["Metric", "Value"],
        ["Target URL", envelope.get("target_url", "")],
        ["Audit ID", envelope.get("audit_id", "")],
        ["Status", envelope.get("status", "")],
        ["Overall Health Score", scores.get("health")],
        ["SEO Score", scores.get("seo")],
        ["AEO Score", scores.get("aeo")],
        ["GEO Score", scores.get("geo")],
        ["WCAG 2.2 Score", scores.get("wcag")],
    ]

    findings_rows: list[list[Any]] = [
        [
            "Pillar",
            "Category",
            "Rule ID",
            "Severity",
            "WCAG Level",
            "Title",
            "Evidence",
            "Recommendation",
            "Verify Check",
        ]
    ]
    for f in envelope.get("findings") or []:
        findings_rows.append(
            [
                f.get("pillar", ""),
                f.get("category", ""),
                f.get("rule_id", ""),
                f.get("severity", ""),
                f.get("wcag_level") or "",
                f.get("title", ""),
                f.get("evidence", ""),
                f.get("recommendation", ""),
                f.get("verify_check", ""),
            ]
        )

    pages_rows: list[list[Any]] = [["URL", "Status Code", "Title", "Canonical", "JS Gap"]]
    for p in envelope.get("pages") or []:
        pages_rows.append(
            [
                p.get("url", ""),
                p.get("status_code"),
                p.get("title") or "",
                p.get("canonical_url") or "",
                "Yes" if p.get("has_js_gap") else "No",
            ]
        )

    sheets = [
        ("Summary", summary_rows),
        ("Findings", findings_rows),
        ("Pages", pages_rows),
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        rels_ct = (
            "application/vnd.openxmlformats-package.relationships+xml"
        )
        wb_ct = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
        )
        ws_ct = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
        )
        content_types = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
            f'<Default Extension="rels" ContentType="{rels_ct}"/>',
            '<Default Extension="xml" ContentType="application/xml"/>',
            f'<Override PartName="/xl/workbook.xml" ContentType="{wb_ct}"/>',
        ]
        for idx in range(1, len(sheets) + 1):
            content_types.append(
                f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="{ws_ct}"/>'
            )
        content_types.append("</Types>")
        zf.writestr("[Content_Types].xml", "".join(content_types))

        office_rel = (
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
        )
        ws_rel = (
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{office_rel}" Target="xl/workbook.xml"/>'
            "</Relationships>",
        )

        wb_sheets = []
        wb_rels = []
        for idx, (name, rows) in enumerate(sheets, start=1):
            wb_sheets.append(f'<sheet name="{escape(name)}" sheetId="{idx}" r:id="rId{idx}"/>')
            wb_rels.append(
                f'<Relationship Id="rId{idx}" Type="{ws_rel}" '
                f'Target="worksheets/sheet{idx}.xml"/>'
            )
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", _build_sheet_xml(rows))

        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(wb_sheets)}</sheets></workbook>',
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(wb_rels)}</Relationships>',
        )

    return buf.getvalue()
