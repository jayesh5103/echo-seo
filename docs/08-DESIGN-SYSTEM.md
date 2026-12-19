# 08 — Design System & Frontend Guidelines (`DESIGN_SYSTEM.md` & `FRONTEND_GUIDELINES.md`)

> **Visual Reference:** *Poe. – Hero header for Echo* (Tran Mau Tri Tam)
> **Design Philosophy:** Steve Jobs & Jony Ive (`agent-skills/skills/design-audit`)

---

## 1. Non-Negotiable Design Principles (Jobs / Ive Contract)
1. **Simplicity Is Architecture**: Every badge, divider, and card must earn its place. If removing it loses no meaning, delete it.
2. **Hierarchy Drives Everything**: Every screen has **one unmistakable primary CTA** (solid `#C88BFF` lavender pill). Secondary actions are outlined or ghost-muted.
3. **Consistency Is Non-Negotiable**: Zero rogue hex colors, paddings, or radii. Every pixel references `src/styles/tokens.css`.
4. **Alignment & Precision**: Strict `4px/8px` spatial grid (`4, 8, 12, 16, 24, 32, 48, 64`), aligned edges across stacked cards, tabular numerals (`font-variant-numeric: tabular-nums`) on all scores and metrics.
5. **Design the Feeling**: Calm, confident, quiet dark glass. Never noisy, crowded, or alarmist.
6. **Responsive Is the Real Design**: Mobile-first (`375px` clean stack, `>= 44x44px` touch targets, zero horizontal overflow).
7. **Self-Dogfooding WCAG 2.2 AA**: Our own UI MUST pass `axe-core` AA (`>= 4.5:1` text contrast, visible `:focus-visible` rings, `prefers-reduced-motion`, full keyboard navigation).

---

## 2. Visual Design Tokens (Extracted from *Poe. – Hero header for Echo*)

### Color Palette
```css
:root {
  /* Ambient Backdrop (Landing Hero Frame Only — subtle & atmospheric) */
  --bg-ambient-blue: #2B6CB0;
  --bg-ambient-amber: #F59E0B;
  --bg-ambient-coral: #EA580C;

  /* Core Dark Glass Surfaces (Elevation = Subtle Brightness Shift) */
  --surface-canvas: #121016;          /* App background */
  --surface-glass-1: #17131D;         /* Main rounded container */
  --surface-glass-2: rgba(29, 24, 39, 0.78); /* Elevated cards */
  --surface-glass-3: rgba(41, 34, 56, 0.85); /* Hover / active / popover */
  --surface-glass-warm: rgba(217, 155, 118, 0.16); /* Optional hero accent glass */

  /* Hairline Borders */
  --border-subtle: rgba(255, 255, 255, 0.10);
  --border-default: rgba(255, 255, 255, 0.14);
  --border-focus: #C88BFF;

  /* Brand & Pop Accents */
  --accent-lavender: #C88BFF;         /* Primary CTA fill & brand badge */
  --accent-lavender-hover: #D6A6FF;
  --accent-lavender-text: #121016;    /* Dark bold label inside lavender pill (>= 8.5:1 contrast!) */
  --accent-gradient-text: linear-gradient(90deg, #F5B7D4 0%, #C88BFF 100%);

  --accent-mint: #C6F3B7;             /* High-contrast highlight card & PASS/PRO pills */
  --accent-mint-text: #0E2312;        /* Dark ink on mint surface */

  --accent-gold: #FFD269;             /* Warning / Medium / Avatar highlight */
  --accent-gold-text: #261B04;

  --accent-coral: #FF7E79;            /* Critical / Fail semantic state (accessible on dark) */

  /* Typography Neutrals */
  --text-primary: #FFFFFF;
  --text-secondary: #B0ABB8;          /* Body copy, nav links (contrast >= 6.8:1 on #121016) */
  --text-muted: #847E91;              /* Captions, metadata (only for large/non-critical or verified >= 4.5:1) */
}
```

### Typography Scale
- **Font Stack**: `'SF Pro Display', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif` (Display/UI) + `'JetBrains Mono', ui-monospace, monospace` (code/JSON-LD/selectors).
- **Scale** (5 clean tiers):
  - `display-hero`: `clamp(2.5rem, 5vw, 4rem)`, `font-weight: 700`, `letter-spacing: -0.03em`, `line-height: 1.05`
  - `h1-page`: `1.875rem` (30px), `font-weight: 600`, `letter-spacing: -0.02em`
  - `h2-section`: `1.25rem` (20px), `font-weight: 600`, `letter-spacing: -0.01em`
  - `body`: `0.9375rem` (15px), `font-weight: 400`, `line-height: 1.55`
  - `caption-micro`: `0.75rem` (12px), `font-weight: 500`, `letter-spacing: 0.01em`

### Shape, Elevation & Motion
- **Radii**: App Shell `20px`, Feature Cards `18px`, Inner Sub-cards `12px`, Buttons & Status Pills `9999px` (full pill).
- **Backdrop Blur**: `backdrop-filter: blur(18px)` for glass panels over ambient glow.
- **Motion**: `180ms cubic-bezier(0.22, 1, 0.36, 1)` for micro-interactions; completely disabled under `@media (prefers-reduced-motion: reduce)`.

---

## 3. Component Primitives (`frontend/src/components/ui/`)
1. **`GlassCard`**: Surface 2 (`--surface-glass-2`), `1px solid var(--border-subtle)`, `18px` radius, optional `mint` highlight variant (`--accent-mint` with `--accent-mint-text` for featured metric cards like *IntelliAudit* / *AI Citability*).
2. **`PillButton`**:
   - `primary`: Solid `--accent-lavender`, `--accent-lavender-text`, `min-height: 44px`, `rounded-full`.
   - `secondary`: Dark transparent fill, `1px solid var(--border-default)`, white text, `rounded-full`.
   - `ghost`: Subtle muted link button.
3. **`StatusBadge`**: `PASS / PRO` (`mint`), `WARN` (`gold`), `CRITICAL` (`coral`), `INFO` (`lavender/muted`). Never color-only—always pair with icon + text label!
4. **`ScoreRing`**: Minimalist radial SVG arc with tabular score (`0–100` or `—` when unverified) and label.
5. **`SkeletonBlock`**: Layout-matched dark shimmer block (`rgba(255,255,255,0.06)`).

---

## 4. Mandatory `design-audit` Gate Before Any UI Release
After building each frontend screen/milestone, run the 15-dimension audit from `agent-skills/skills/design-audit`:
1. Visual Hierarchy · 2. Spacing & Rhythm · 3. Typography · 4. Color · 5. Alignment & Grid · 6. Components · 7. Iconography · 8. Motion & Transitions · 9. Empty States · 10. Loading States · 11. Error States · 12. Dark Mode Elevation · 13. Density · 14. Responsiveness (`375px` & `1440px`) · 15. Accessibility (`axe-core` + keyboard walkthrough).
Log updates to `progress.txt` and `LESSONS.md`.
