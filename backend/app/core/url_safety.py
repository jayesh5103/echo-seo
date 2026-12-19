"""SSRF protection, obfuscated-IP canonicalization, DNS validation, and safe IP pinning."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from dataclasses import dataclass
from urllib.parse import urlparse, urlunparse

import idna

_IPV4_OBFUSCATED_RE = re.compile(
    r"^(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+)){0,3}$",
    re.IGNORECASE,
)

_SHARED_ADDRESS_SPACE = ipaddress.ip_network("100.64.0.0/10")

_UNSAFE_IPV6_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "::/96",
        "64:ff9b::/96",
        "64:ff9b:1::/48",
        "2001::/32",
        "2001:10::/28",
        "2001:20::/28",
        "2001:db8::/32",
        "2002::/16",
        "3fff::/20",
        "fc00::/7",
        "fe80::/10",
        "fec0::/10",
        "ff00::/8",
    )
)

_BLOCKED_HOSTNAMES: frozenset[str] = frozenset(
    {
        "localhost",
        "ip6-localhost",
        "ip6-loopback",
        "metadata",
        "metadata.goog",
        "metadata.google.internal",
        "metadata.azure.com",
        "metadata.ec2.internal",
        "metadata.oraclecloud.com",
        "127.0.0.1",
        "0.0.0.0",
        "::1",
        "169.254.169.254",
        "100.100.100.200",
        "fd00:ec2::254",
        "fd20:ce::254",
        "192.0.0.192",
    }
)

_NEVER_ALLOWLISTABLE: frozenset[str] = frozenset(
    {
        "metadata",
        "metadata.goog",
        "metadata.google.internal",
        "metadata.azure.com",
        "metadata.ec2.internal",
        "metadata.oraclecloud.com",
        "169.254.169.254",
        "100.100.100.200",
        "fd00:ec2::254",
        "fd20:ce::254",
        "192.0.0.192",
        "0.0.0.0",
    }
)

DEFAULT_USER_AGENT = "EchoSEO/0.1 (+https://github.com/jayesh5103/echo-seo)"


class URLSafetyError(ValueError):
    """Raised when a URL fails SSRF safety or authority validation."""


@dataclass(frozen=True)
class ValidatedTarget:
    """Normalized URL and pre-resolved, SSRF-verified IP address."""

    url: str
    scheme: str
    hostname: str
    port: int
    pinned_ip: str
    all_ips: tuple[str, ...]


def is_safe_ip(ip_str: str) -> bool:
    """Return True iff `ip_str` is a globally routable public unicast IP."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    if ip.version == 6:
        if ip.scope_id is not None:
            return False
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif any(ip in network for network in _UNSAFE_IPV6_NETWORKS):
            return False

    return not (
        ip.is_private
        or (ip.version == 4 and ip in _SHARED_ADDRESS_SPACE)
        or ip.is_loopback
        or ip.is_reserved
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
    )


def _is_allowlistable_ip(ip_str: str) -> bool:
    """Return True when an explicit local target allowlist may target this IP."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if ip.version == 6 and ip.scope_id is not None:
        return False
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.version == 6 and ip.sixtofour is not None:
        ip = ip.sixtofour
    if str(ip) in _NEVER_ALLOWLISTABLE:
        return False
    if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        return False
    if ip.is_loopback:
        return True
    return not ip.is_reserved


def normalize_hostname(raw_host: str) -> str:
    """Canonicalize DNS hostnames, IDNA labels, and obfuscated IPv4 literals."""
    host = raw_host.strip().rstrip(".").lower()
    if not host:
        raise URLSafetyError("URL hostname is empty")
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]

    if _IPV4_OBFUSCATED_RE.match(host):
        try:
            packed = socket.inet_aton(host)
            return socket.inet_ntoa(packed)
        except OSError as exc:
            raise URLSafetyError(f"Malformed IPv4 literal: {host}") from exc

    try:
        ip_obj = ipaddress.ip_address(host)
        return str(ip_obj)
    except ValueError:
        pass

    try:
        return idna.encode(host, uts46=True).decode("ascii").lower()
    except idna.IDNAError as exc:
        raise URLSafetyError(f"Invalid IDNA hostname: {host}") from exc


def _raw_authority(url: str) -> str:
    match = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://([^/?#]*)", url)
    return match.group(1) if match else ""


def _reject_authority_confusion(url: str, parsed_url: object) -> None:
    """Reject whitespace, control chars, backslashes, percent-encoding, and userinfo."""
    if (
        not isinstance(url, str)
        or url != url.strip()
        or any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in url)
    ):
        raise URLSafetyError("URL contains whitespace or ASCII control characters")

    authority = _raw_authority(url)
    netloc = getattr(parsed_url, "netloc", "") or ""
    username = getattr(parsed_url, "username", None)
    password = getattr(parsed_url, "password", None)
    lower_url = url.lower()

    if "\\" in authority or "%5c" in authority.lower() or "\\" in netloc:
        raise URLSafetyError("URL authority contains a backslash")
    if "%" in authority or "%" in netloc:
        raise URLSafetyError("URL authority contains percent-encoding")
    if username is not None or password is not None or "@" in authority or "@" in netloc:
        raise URLSafetyError("URL userinfo credentials are not permitted")
    if "#@" in lower_url or "%23@" in lower_url:
        raise URLSafetyError("URL fragment/userinfo confusion rejected")


def _parse_local_allowlist(raw_env: str | None = None) -> tuple[tuple[str, int | None], ...]:
    raw = raw_env if raw_env is not None else os.environ.get("ECHO_LOCAL_TARGETS", "")
    if not raw.strip():
        return ()
    entries: list[tuple[str, int | None]] = []
    for part in raw.split(","):
        item = part.strip()
        if not item:
            continue
        if item.count(":") > 1 and "[" not in item:
            host_raw, port = item, None
        else:
            parsed = urlparse(f"//{item}")
            host_raw = parsed.hostname or ""
            port = parsed.port
        if not host_raw:
            continue
        try:
            entries.append((normalize_hostname(host_raw), port))
        except URLSafetyError:
            continue
    return tuple(entries)


def _is_allowlisted_target(hostname: str, port: int, local_targets: str | None = None) -> bool:
    if hostname in _NEVER_ALLOWLISTABLE:
        return False
    for entry_host, entry_port in _parse_local_allowlist(local_targets):
        if entry_host == hostname and (entry_port is None or entry_port == port):
            return True
    return False


def validate_url_syntax(
    url: str, *, allow_local: bool = False, local_targets: str | None = None
) -> str:
    """Validate URL syntax and reject hard-blocked hosts/private IP literals without DNS."""
    if not isinstance(url, str) or not url:
        raise URLSafetyError("URL must be a non-empty string")
    parsed = urlparse(url)
    _reject_authority_confusion(url, parsed)

    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise URLSafetyError("Only http and https URLs are allowed")

    try:
        explicit_port = parsed.port
    except ValueError as exc:
        raise URLSafetyError("Invalid port in URL") from exc

    if not parsed.hostname:
        raise URLSafetyError("URL must contain a hostname")

    host = normalize_hostname(parsed.hostname)
    port = explicit_port or (443 if scheme == "https" else 80)

    if host in _NEVER_ALLOWLISTABLE:
        raise URLSafetyError(f"Blocked metadata or unspecified host: {host}")

    allowlisted = allow_local and _is_allowlisted_target(host, port, local_targets)
    if not allowlisted and host in _BLOCKED_HOSTNAMES:
        raise URLSafetyError(f"Blocked non-public hostname: {host}")

    try:
        ipaddress.ip_address(host)
        is_literal_ip = True
    except ValueError:
        is_literal_ip = False

    if is_literal_ip:
        allowed = _is_allowlistable_ip(host) if allowlisted else is_safe_ip(host)
        if not allowed:
            raise URLSafetyError(f"Blocked non-public IP address: {host}")

    netloc = f"[{host}]" if ":" in host else host
    if explicit_port and not (
        (scheme == "http" and explicit_port == 80) or (scheme == "https" and explicit_port == 443)
    ):
        netloc = f"{netloc}:{explicit_port}"

    path = parsed.path or "/"
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def validate_url(url: str) -> bool:
    """Return True if URL passes syntactic SSRF checks, False otherwise."""
    try:
        validate_url_syntax(url)
        return True
    except URLSafetyError:
        return False


def validate_url_strict(
    url: str,
    *,
    allow_local: bool = False,
    local_targets: str | None = None,
) -> ValidatedTarget:
    """Resolve DNS in IPv4/IPv6, verify every IP is safe, and return pinned IP."""
    normalized_url = validate_url_syntax(url, allow_local=allow_local, local_targets=local_targets)
    parsed = urlparse(normalized_url)
    host = normalize_hostname(parsed.hostname or "")
    scheme = parsed.scheme.lower()
    port = parsed.port or (443 if scheme == "https" else 80)
    allowlisted = allow_local and _is_allowlisted_target(host, port, local_targets)

    try:
        addr_info = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise URLSafetyError(f"DNS resolution failed for {host}: {exc}") from exc

    resolved_ips: list[str] = []
    seen: set[str] = set()
    for _family, _socktype, _proto, _canon, sockaddr in addr_info:
        ip_str = str(sockaddr[0]).split("%")[0]
        if ip_str not in seen:
            seen.add(ip_str)
            resolved_ips.append(ip_str)

    if not resolved_ips:
        raise URLSafetyError(f"DNS returned no addresses for {host}")

    for ip_str in resolved_ips:
        ip_ok = _is_allowlistable_ip(ip_str) if allowlisted else is_safe_ip(ip_str)
        if not ip_ok:
            raise URLSafetyError(f"DNS resolved {host} to unsafe IP {ip_str}")

    ipv4_candidates = [ip for ip in resolved_ips if ":" not in ip]
    pinned = ipv4_candidates[0] if ipv4_candidates else resolved_ips[0]

    return ValidatedTarget(
        url=normalized_url,
        scheme=scheme,
        hostname=host,
        port=port,
        pinned_ip=pinned,
        all_ips=tuple(resolved_ips),
    )


def is_same_origin(url_a: str, url_b: str) -> bool:
    """Compare scheme, normalized host, and effective port between two URLs."""
    pa, pb = urlparse(url_a), urlparse(url_b)
    sa, sb = pa.scheme.lower(), pb.scheme.lower()
    if sa != sb or not pa.hostname or not pb.hostname:
        return False
    ha = normalize_hostname(pa.hostname)
    hb = normalize_hostname(pb.hostname)
    porta = pa.port or (443 if sa == "https" else 80)
    portb = pb.port or (443 if sb == "https" else 80)
    return ha == hb and porta == portb
