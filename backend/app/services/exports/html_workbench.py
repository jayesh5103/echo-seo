"""Interactive XSS-safe HTML Workbench exporter in Poe/Echo dark-glass theme."""

from __future__ import annotations

import html
from typing import Any


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else "—"), quote=True)


def _fmt(val: Any) -> str:
    return f"{val:.1f}" if isinstance(val, (int, float)) else "—"


def export_html_workbench(envelope: dict[str, Any]) -> str:
    """Generate a self-contained, XSS-escaped interactive HTML Workbench report."""
    scores = envelope.get("scores") or {}
    findings = envelope.get("findings") or []
    target_url = _esc(envelope.get("target_url", ""))

    rows_html: list[str] = []
    for f in findings[:250]:
        sev = _esc(f.get("severity", "Info"))
        pillar = _esc(f.get("pillar", "SEO"))
        rows_html.append(
            f"<tr data-pillar='{pillar}' data-severity='{sev}'>"
            f"<td><span class='badge badge-{sev.lower()}'>{sev}</span></td>"
            f"<td>{pillar}</td>"
            f"<td><strong>{_esc(f.get('title', ''))}</strong>"
            f"<div class='muted'>{_esc(f.get('evidence', ''))}</div></td>"
            f"<td>{_esc(f.get('recommendation', ''))}</td>"
            f"<td><code>{_esc(f.get('verify_check', ''))}</code></td>"
            "</tr>"
        )

    table_body = "\n".join(rows_html) or "<tr><td colspan='5'>No findings recorded.</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>EchoSEO Workbench — {target_url}</title>
<style>
  :root {{
    --bg: #121016; --card: #17131d; --border: rgba(255,255,255,0.12);
    --text: #ffffff; --muted: #b0abb8; --lavender: #c88bff;
    --mint: #c6f3b7; --gold: #ffd269; --coral: #ff7e79;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: Inter, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); padding: 32px; line-height: 1.5;
  }}
  .shell {{ max-width: 1180px; margin: 0 auto; }}
  .header {{
    display: flex; flex-wrap: wrap; justify-content: space-between;
    align-items: center; gap: 16px; margin-bottom: 24px;
  }}
  .grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 16px; margin-bottom: 24px;
  }}
  .card {{
    background: var(--card); border: 1px solid var(--border);
    border-radius: 18px; padding: 20px;
  }}
  .card.mint {{ background: var(--mint); color: #0e2312; }}
  .score {{ font-size: 2rem; font-weight: 700; font-variant-numeric: tabular-nums; }}
  .filters {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }}
  .pill {{
    border: 1px solid var(--border); background: transparent; color: var(--text);
    border-radius: 9999px; padding: 8px 16px; cursor: pointer;
  }}
  .pill.active {{
    background: var(--lavender); color: #121016;
    border-color: var(--lavender); font-weight: 600;
  }}
  table {{
    width: 100%; border-collapse: collapse; background: var(--card);
    border-radius: 18px; overflow: hidden;
  }}
  th, td {{
    text-align: left; padding: 12px 14px; border-bottom: 1px solid var(--border);
    vertical-align: top; font-size: 0.9rem;
  }}
  .muted {{ color: var(--muted); font-size: 0.82rem; margin-top: 4px; }}
  .badge {{
    display: inline-block; padding: 2px 10px; border-radius: 9999px;
    font-size: 0.75rem; font-weight: 600;
  }}
  .badge-critical {{ background: rgba(255,126,121,0.2); color: var(--coral); }}
  .badge-high {{ background: rgba(255,126,121,0.14); color: var(--coral); }}
  .badge-medium {{ background: rgba(255,210,105,0.2); color: var(--gold); }}
  .badge-low, .badge-info {{ background: rgba(200,139,255,0.16); color: var(--lavender); }}
  code {{ font-family: ui-monospace, monospace; font-size: 0.8rem; color: var(--mint); }}
</style>
</head>
<body>
<main class="shell">
  <div class="header">
    <div>
      <h1>EchoSEO Audit Workbench</h1>
      <div class="muted">
        Target: {target_url} · Audit ID: {_esc(envelope.get('audit_id', ''))}
      </div>
    </div>
  </div>
  <section class="grid" aria-label="Pillar Scores">
    <div class="card mint">
      <div>Overall Health</div><div class="score">{_fmt(scores.get('health'))}</div>
    </div>
    <div class="card"><div>Classic SEO</div><div class="score">{_fmt(scores.get('seo'))}</div></div>
    <div class="card"><div>AEO</div><div class="score">{_fmt(scores.get('aeo'))}</div></div>
    <div class="card">
      <div>GEO &amp; Agentic</div><div class="score">{_fmt(scores.get('geo'))}</div>
    </div>
    <div class="card"><div>WCAG 2.2</div><div class="score">{_fmt(scores.get('wcag'))}</div></div>
  </section>
  <div class="filters" role="group" aria-label="Filter findings by pillar">
    <button class="pill active" onclick="filterPillar('ALL', this)">All Pillars</button>
    <button class="pill" onclick="filterPillar('SEO', this)">SEO</button>
    <button class="pill" onclick="filterPillar('AEO', this)">AEO</button>
    <button class="pill" onclick="filterPillar('GEO', this)">GEO</button>
    <button class="pill" onclick="filterPillar('WCAG', this)">WCAG</button>
  </div>
  <table>
    <thead>
      <tr>
        <th>Severity</th><th>Pillar</th><th>Issue &amp; Evidence</th>
        <th>Recommendation</th><th>Verify Check</th>
      </tr>
    </thead>
    <tbody id="findings-body">{table_body}</tbody>
  </table>
</main>
<script>
function filterPillar(pillar, btn) {{
  document.querySelectorAll('.filters .pill').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('#findings-body tr').forEach(row => {{
    row.style.display = (pillar === 'ALL' || row.dataset.pillar === pillar) ? '' : 'none';
  }});
}}
</script>
</body>
</html>"""
