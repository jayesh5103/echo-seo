"""Fix Kit & Full Deliverable Bundle ZIP exporter."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

from app.services.exports.html_workbench import export_html_workbench
from app.services.exports.markdown_exp import (
    export_action_plan_markdown,
    export_full_audit_markdown,
)


def export_fix_kit_zip(
    envelope: dict[str, Any],
    fix_kit_items: list[dict[str, Any]],
) -> bytes:
    """Bundle audit-data.json, Markdown reports, HTML Workbench, and Fix Kit files into a ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("audit-data.json", json.dumps(envelope, indent=2))
        zf.writestr("FULL-AUDIT-REPORT.md", export_full_audit_markdown(envelope))
        zf.writestr("ACTION-PLAN.md", export_action_plan_markdown(envelope))
        zf.writestr("audit-workbench.html", export_html_workbench(envelope))
        for item in fix_kit_items:
            fname = str(item.get("filename", "fix.txt")).lstrip("/")
            zf.writestr(f"fix-kit/{fname}", str(item.get("content", "")))
    return buf.getvalue()
