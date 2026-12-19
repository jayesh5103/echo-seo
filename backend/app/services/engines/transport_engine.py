"""TLS certificate, security header, and HTTPS/www redirect hygiene checks."""

from __future__ import annotations

import socket
import ssl
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx

from app.core.url_safety import URLSafetyError, validate_url_strict
from app.services.crawler.fetcher import safe_fetch

ONE_YEAR_SECONDS = 31_536_000
EXPIRY_WARN_DAYS = 14
OLD_TLS_PROTOCOLS = frozenset({"SSLv3", "TLSv1", "TLSv1.1"})


@dataclass
class TransportFinding:
    """Normalized transport/security finding."""

    rule_id: str
    severity: str
    title: str
    evidence: str
    recommendation: str


@dataclass
class SecurityHeaderAnalysis:
    """Graded response security headers and cookie flags (names only)."""

    hsts_present: bool = False
    hsts_max_age: int | None = None
    hsts_preload_ready: bool = False
    csp_present: bool = False
    csp_report_only: bool = False
    csp_frame_ancestors: bool = False
    x_content_type_options_ok: bool = False
    x_frame_options: str | None = None
    referrer_policy: str | None = None
    permissions_policy_present: bool = False
    cookie_issues: list[dict[str, Any]] = field(default_factory=list)
    findings: list[TransportFinding] = field(default_factory=list)


def _parse_hsts_directives(header_value: str) -> tuple[int | None, bool, bool]:
    max_age: int | None = None
    include_subdomains = False
    preload = False
    for raw_part in header_value.split(";"):
        part = raw_part.strip().lower()
        if not part:
            continue
        if part == "includesubdomains":
            include_subdomains = True
        elif part == "preload":
            preload = True
        elif part.startswith("max-age="):
            raw_val = part.split("=", 1)[1].strip().strip('"')
            if raw_val.isdigit():
                max_age = int(raw_val)
    return max_age, include_subdomains, preload


def analyze_security_headers(
    headers: dict[str, str],
    raw_cookies: list[str] | None = None,
    *,
    is_https: bool = True,
) -> SecurityHeaderAnalysis:
    """Pure analyzer for security headers and cookie hygiene (never leaks cookie values)."""
    lower = {k.lower(): v for k, v in headers.items()}
    result = SecurityHeaderAnalysis()

    # 1. HSTS
    hsts_val = lower.get("strict-transport-security")
    if hsts_val:
        result.hsts_present = True
        max_age, inc_sub, preload = _parse_hsts_directives(hsts_val)
        result.hsts_max_age = max_age
        result.hsts_preload_ready = (
            is_https and max_age is not None and max_age >= ONE_YEAR_SECONDS and inc_sub and preload
        )
        if max_age is None or max_age < ONE_YEAR_SECONDS:
            result.findings.append(
                TransportFinding(
                    rule_id="transport-hsts-short-max-age",
                    severity="Low",
                    title="HSTS max-age is shorter than 1 year",
                    evidence=f"Strict-Transport-Security: {hsts_val[:120]}",
                    recommendation="Set max-age=31536000 (1 year) or greater.",
                )
            )
    elif is_https:
        result.findings.append(
            TransportFinding(
                rule_id="transport-missing-hsts",
                severity="Medium",
                title="Missing Strict-Transport-Security (HSTS) header",
                evidence="HTTPS response omitted Strict-Transport-Security",
                recommendation=(
                    "Add Strict-Transport-Security: max-age=31536000; includeSubDomains."
                ),
            )
        )

    # 2. CSP
    csp_val = lower.get("content-security-policy")
    csp_ro = lower.get("content-security-policy-report-only")
    if csp_val:
        result.csp_present = True
        result.csp_frame_ancestors = "frame-ancestors" in csp_val.lower()
    elif csp_ro:
        result.csp_report_only = True
        result.csp_frame_ancestors = "frame-ancestors" in csp_ro.lower()
    else:
        result.findings.append(
            TransportFinding(
                rule_id="transport-missing-csp",
                severity="Low",
                title="Missing Content-Security-Policy header",
                evidence="No Content-Security-Policy header on response",
                recommendation="Configure a Content-Security-Policy to mitigate XSS/injection.",
            )
        )

    # 3. X-Content-Type-Options
    xcto = lower.get("x-content-type-options", "").strip().lower()
    result.x_content_type_options_ok = xcto == "nosniff"
    if not result.x_content_type_options_ok:
        result.findings.append(
            TransportFinding(
                rule_id="transport-missing-xcto",
                severity="Low",
                title="Missing or invalid X-Content-Type-Options",
                evidence=f"Observed: {xcto or 'absent'}",
                recommendation="Serve X-Content-Type-Options: nosniff.",
            )
        )

    # 4. Framing
    xfo = lower.get("x-frame-options")
    result.x_frame_options = xfo
    if not xfo and not result.csp_frame_ancestors:
        result.findings.append(
            TransportFinding(
                rule_id="transport-missing-frame-protection",
                severity="Low",
                title="Missing clickjacking frame protection",
                evidence="Neither X-Frame-Options nor CSP frame-ancestors is set",
                recommendation="Set X-Frame-Options: SAMEORIGIN or CSP frame-ancestors 'self'.",
            )
        )

    # 5. Referrer-Policy & Permissions-Policy
    ref_pol = lower.get("referrer-policy")
    result.referrer_policy = ref_pol
    if not ref_pol:
        result.findings.append(
            TransportFinding(
                rule_id="transport-missing-referrer-policy",
                severity="Info",
                title="Missing Referrer-Policy header",
                evidence="No Referrer-Policy header present",
                recommendation="Add Referrer-Policy: strict-origin-when-cross-origin.",
            )
        )
    result.permissions_policy_present = "permissions-policy" in lower

    # 6. Cookie attributes (names only)
    for raw_cookie in (raw_cookies or [])[:40]:
        parts = [p.strip() for p in raw_cookie.split(";") if p.strip()]
        if not parts:
            continue
        cookie_name = parts[0].split("=", 1)[0].strip()
        attrs = {p.lower().split("=", 1)[0]: p for p in parts[1:]}
        issues: list[str] = []
        if is_https and "secure" not in attrs:
            issues.append("missing Secure")
        if "httponly" not in attrs:
            issues.append("missing HttpOnly")
        if "samesite" not in attrs:
            issues.append("missing SameSite")
        if issues:
            result.cookie_issues.append({"name": cookie_name, "issues": issues})

    return result


def inspect_tls_certificate(
    hostname: str,
    pinned_ip: str,
    *,
    port: int = 443,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Read TLS certificate metadata connecting directly to `pinned_ip` with SNI."""
    ctx = ssl.create_default_context()
    try:
        with (
            socket.create_connection((pinned_ip, port), timeout=timeout) as raw_sock,
            ctx.wrap_socket(raw_sock, server_hostname=hostname) as tls_sock,
        ):
            cert = tls_sock.getpeercert() or {}
            protocol = tls_sock.version()
            cipher_info = tls_sock.cipher()
    except ssl.SSLCertVerificationError as exc:
        return {
            "verified": False,
            "verify_error": str(exc.verify_message or exc),
            "verify_code": exc.verify_code,
        }
    except OSError as exc:
        return {"verified": False, "error": f"TLS connection failed: {type(exc).__name__}"}

    not_after_raw = cert.get("notAfter")
    days_left: int | None = None
    expired = False
    if isinstance(not_after_raw, str):
        expires_at = datetime.strptime(not_after_raw, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
        days_left = int((expires_at - datetime.now(UTC)).total_seconds() // 86400)
        expired = days_left < 0

    san_raw = cert.get("subjectAltName")
    san_list: list[str] = []
    if isinstance(san_raw, tuple):
        for entry in san_raw:
            if isinstance(entry, tuple) and len(entry) == 2 and entry[0] == "DNS":
                san_list.append(str(entry[1]))
            if len(san_list) >= 100:
                break

    return {
        "verified": True,
        "protocol": protocol,
        "weak_protocol": protocol in OLD_TLS_PROTOCOLS,
        "cipher": cipher_info[0] if cipher_info else None,
        "days_until_expiry": days_left,
        "expired": expired,
        "san": san_list,
    }


async def run_transport_check(
    url: str,
    *,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Run full transport audit: TLS handshake, security headers, and HTTP->HTTPS redirect."""
    try:
        target = validate_url_strict(url, allow_local=allow_local, local_targets=local_targets)
    except URLSafetyError as exc:
        return {"url": url, "error": str(exc)}

    tls_info: dict[str, Any]
    if target.scheme == "https" and transport is None:
        tls_info = inspect_tls_certificate(target.hostname, target.pinned_ip, port=target.port)
    else:
        tls_info = {"skipped": "non-https or mocked transport"}

    main_res = await safe_fetch(
        target.url,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    header_analysis = analyze_security_headers(
        main_res.headers,
        main_res.raw_cookies,
        is_https=main_res.final_url.startswith("https://"),
    )

    # Check http -> https upgrade
    parsed = urlparse(target.url)
    http_url = urlunparse(("http", parsed.netloc, parsed.path or "/", "", parsed.query, ""))
    http_res = await safe_fetch(
        http_url,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    redirects_to_https = http_res.final_url.startswith("https://")
    one_hop_https = redirects_to_https and len(http_res.redirect_chain) == 1

    findings = list(header_analysis.findings)
    if not redirects_to_https and not http_res.error:
        findings.append(
            TransportFinding(
                rule_id="transport-http-no-https-redirect",
                severity="Critical",
                title="HTTP URL does not redirect to HTTPS",
                evidence=f"{http_url} stayed on {http_res.final_url}",
                recommendation="Configure a single 301 redirect from HTTP to HTTPS.",
            )
        )
    if tls_info.get("verified") is False:
        findings.append(
            TransportFinding(
                rule_id="transport-tls-invalid",
                severity="Critical",
                title="TLS certificate verification failed",
                evidence=str(tls_info.get("verify_error") or tls_info.get("error")),
                recommendation="Install a valid trusted TLS certificate covering this hostname.",
            )
        )
    elif isinstance(tls_info.get("days_until_expiry"), int) and (
        tls_info["days_until_expiry"] <= EXPIRY_WARN_DAYS
    ):
        findings.append(
            TransportFinding(
                rule_id="transport-tls-expiring-soon",
                severity="High",
                title="TLS certificate expires soon",
                evidence=f"Expires in {tls_info['days_until_expiry']} days",
                recommendation="Renew TLS certificate and enable automated ACME renewal.",
            )
        )

    return {
        "url": target.url,
        "status_code": main_res.status_code,
        "tls": tls_info,
        "headers": {
            "hsts_present": header_analysis.hsts_present,
            "hsts_max_age": header_analysis.hsts_max_age,
            "hsts_preload_ready": header_analysis.hsts_preload_ready,
            "csp_present": header_analysis.csp_present,
            "x_content_type_options_ok": header_analysis.x_content_type_options_ok,
            "x_frame_options": header_analysis.x_frame_options,
            "referrer_policy": header_analysis.referrer_policy,
            "permissions_policy_present": header_analysis.permissions_policy_present,
            "cookie_issues": header_analysis.cookie_issues,
        },
        "http_to_https": {
            "redirects_to_https": redirects_to_https,
            "one_hop": one_hop_https,
            "hops": len(http_res.redirect_chain),
            "final_url": http_res.final_url,
        },
        "findings": [f.__dict__ for f in findings],
    }
