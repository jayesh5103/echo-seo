"""A4 Executive PDF exporter (Playwright Chromium with pure-Python PDF 1.4 fallback)."""

from __future__ import annotations

from typing import Any

from app.services.exports.html_workbench import export_html_workbench


def _pdf_escape(text: str) -> str:
    ascii_safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_fallback_a4_pdf(envelope: dict[str, Any]) -> bytes:
    """Build a valid deterministic A4 `%PDF-1.4` executive summary without external deps."""
    scores = envelope.get("scores") or {}
    lines = [
        f"EchoSEO Executive Audit Report - {envelope.get('target_url', '')}",
        f"Audit ID: {envelope.get('audit_id', '')} | Status: {envelope.get('status', '')}",
        (
            f"Scores => Health: {scores.get('health', '—')} | SEO: {scores.get('seo', '—')} | "
            f"AEO: {scores.get('aeo', '—')} | GEO: {scores.get('geo', '—')} | "
            f"WCAG: {scores.get('wcag', '—')}"
        ),
        "Top Priority Actions:",
    ]
    for idx, p in enumerate((envelope.get("top_priorities") or [])[:25], start=1):
        lines.append(
            f"{idx}. [{p.get('severity', '')}/{p.get('pillar', '')}] {str(p.get('title', ''))[:85]}"
        )

    stream_cmds = ["BT", "/F1 11 Tf", "50 790 Td", "16 TL"]
    for i, ln in enumerate(lines):
        if i == 0:
            stream_cmds.append(f"({_pdf_escape(ln)}) Tj")
        else:
            stream_cmds.append(f"T* ({_pdf_escape(ln)}) Tj")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    )
    out.extend(trailer.encode("ascii"))
    return bytes(out)


async def export_audit_pdf(
    envelope: dict[str, Any],
    *,
    use_playwright: bool = False,
) -> bytes:
    """Export audit report as A4 PDF (Playwright print-to-PDF when enabled, else pure PDF)."""
    if use_playwright:
        try:
            from playwright.async_api import async_playwright

            html_doc = export_html_workbench(envelope)
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                try:
                    page = await browser.new_page()
                    await page.set_content(html_doc, wait_until="load")
                    return await page.pdf(format="A4", print_background=True)
                finally:
                    await browser.close()
        except Exception:  # pragma: no cover - fallback when Chromium unavailable
            pass
    return render_fallback_a4_pdf(envelope)
