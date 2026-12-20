"""Deterministic draft humanizer: Unicode watermark stripper & conservative cliché swaps."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Invisible watermark & bidi control characters (excluding U+200D when inside emoji ZWJ)
_ALWAYS_STRIP_CHARS = frozenset(
    {
        "\u200b",  # Zero-width space
        "\u200c",  # Zero-width non-joiner
        "\u2060",  # Word joiner
        "\ufeff",  # BOM / zero-width no-break space
        "\u00ad",  # Soft hyphen
        "\u180e",  # Mongolian vowel separator
        "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",  # Bidi embeddings/overrides
        "\u2066", "\u2067", "\u2068", "\u2069",  # Bidi isolates
    }
)

# Conservative, meaning-preserving AI cliché replacements
CLICHE_REPLACEMENTS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (
        re.compile(r"\bin today'?s fast-paced digital landscape,?\s*", re.I),
        "today, ",
        "in today's fast-paced digital landscape",
    ),
    (re.compile(r"\bit is important to note that\s+", re.I), "", "it is important to note that"),
    (re.compile(r"\bdelve into\b", re.I), "explore", "delve into"),
    (re.compile(r"\bunlock the power of\b", re.I), "use", "unlock the power of"),
    (re.compile(r"\ba game[- ]changer\b", re.I), "a major shift", "game-changer"),
    (re.compile(r"\btapestry of\b", re.I), "mix of", "tapestry of"),
    (re.compile(r"\bleverage\b", re.I), "use", "leverage"),
    (re.compile(r"\bseamlessly\b", re.I), "smoothly", "seamlessly"),
    (re.compile(r"\bmoreover,\s*", re.I), "Also, ", "moreover,"),
    (re.compile(r"\bfurthermore,\s*", re.I), "In addition, ", "furthermore,"),
)


@dataclass
class HumanizerResult:
    """Output of deterministic draft humanization with audit log."""

    cleaned_text: str
    watermarks_removed: int
    cliches_replaced: int
    changes: list[dict[str, Any]] = field(default_factory=list)


def _is_emoji_codepoint(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x1F300 <= cp <= 0x1FAFF
        or 0x2600 <= cp <= 0x27BF
        or cp in (0xFE0F, 0xFE0E, 0x200D)
    )


def strip_invisible_watermarks(text: str) -> tuple[str, int]:
    """Strip hidden Unicode watermarks while preserving valid emoji ZWJ sequences."""
    out: list[str] = []
    removed = 0
    n = len(text)
    for i, ch in enumerate(text):
        cp = ord(ch)
        # Unicode Tag characters (U+E0000..U+E007F)
        if 0xE0000 <= cp <= 0xE007F:
            removed += 1
            continue
        if ch in _ALWAYS_STRIP_CHARS:
            removed += 1
            continue
        if ch == "\u200d":
            prev_ch = text[i - 1] if i > 0 else ""
            next_ch = text[i + 1] if i + 1 < n else ""
            if _is_emoji_codepoint(prev_ch) and _is_emoji_codepoint(next_ch):
                out.append(ch)
            else:
                removed += 1
            continue
        out.append(ch)
    return "".join(out), removed


def humanize_draft(text: str, *, apply_cliche_swaps: bool = True) -> HumanizerResult:
    """Remove invisible Unicode watermarks and apply conservative cliché replacements."""
    stripped, wm_count = strip_invisible_watermarks(text)
    changes: list[dict[str, Any]] = []
    if wm_count > 0:
        changes.append(
            {
                "type": "watermark_strip",
                "original": "<invisible unicode characters>",
                "replacement": "<removed>",
                "count": wm_count,
            }
        )

    current = stripped
    cliches_total = 0
    if apply_cliche_swaps:
        for pattern, replacement, label in CLICHE_REPLACEMENTS:
            current, count = pattern.subn(replacement, current)
            if count > 0:
                cliches_total += count
                changes.append(
                    {
                        "type": "cliche_swap",
                        "original": label,
                        "replacement": replacement.strip() or "<removed>",
                        "count": count,
                    }
                )

    return HumanizerResult(
        cleaned_text=current,
        watermarks_removed=wm_count,
        cliches_replaced=cliches_total,
        changes=changes,
    )
