"""Secret redaction utilities to ensure tokens and API keys never enter logs or errors."""

from __future__ import annotations

import re

_GOOGLE_API_KEY_RE = re.compile(r"AIza[0-9A-Za-z_-]{10,}")
_OAUTH_TOKEN_LITERAL_RE = re.compile(
    r"(?:ya29\.[0-9A-Za-z._-]+|1//[0-9A-Za-z._-]+|GOCSPX-[0-9A-Za-z._-]+)"
)
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]+=*", re.IGNORECASE)
_QUERY_KEY_RE = re.compile(r"([?&](?:key|access_token|refresh_token|client_secret)=)[^&\s'\"<>)]+")
_JSON_SECRET_RE = re.compile(
    r'("(?:access_token|refresh_token|client_secret|id_token|private_key|api_key|password)"\s*:\s*")[^"]*(")',
    re.IGNORECASE,
)


def redact_secrets(value: object, *, max_len: int | None = None) -> str:
    """Scrub Google API keys, OAuth bearer/refresh tokens, and JSON secrets from text."""
    text = str(value)
    text = _QUERY_KEY_RE.sub(r"\1<REDACTED>", text)
    text = _JSON_SECRET_RE.sub(r"\1<REDACTED>\2", text)
    text = _BEARER_RE.sub("Bearer <REDACTED>", text)
    text = _OAUTH_TOKEN_LITERAL_RE.sub("<REDACTED_TOKEN>", text)
    text = _GOOGLE_API_KEY_RE.sub("<REDACTED_API_KEY>", text)
    if max_len is not None and len(text) > max_len:
        return text[: max_len - 3] + "..."
    return text
