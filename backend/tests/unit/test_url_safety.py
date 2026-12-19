"""Unit tests for SSRF protection, obfuscated IPs, DNS rebinding, and allowlists."""

from __future__ import annotations

import socket

import pytest

from app.core.url_safety import (
    URLSafetyError,
    is_safe_ip,
    is_same_origin,
    normalize_hostname,
    validate_url,
    validate_url_strict,
    validate_url_syntax,
)


def test_is_safe_ip_blocks_private_loopback_metadata_and_unsafe_ipv6() -> None:
    """Private, loopback, link-local, CGNAT, NAT64, Teredo, and zone-ID IPs must fail."""
    assert is_safe_ip("93.184.216.34") is True
    assert is_safe_ip("2606:2800:220:1:248:1893:25c8:1946") is True

    unsafe_ips = [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.5",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "100.100.100.200",
        "0.0.0.0",
        "::1",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
        "fe80::1",
        "fe80::1%eth0",
        "fd00:ec2::254",
        "64:ff9b::127.0.0.1",
        "2001::1",
        "2002:7f00:1::",
        "not-an-ip",
    ]
    for ip in unsafe_ips:
        assert is_safe_ip(ip) is False, f"Expected unsafe IP to be blocked: {ip}"


def test_obfuscated_ipv4_and_authority_confusion_blocked() -> None:
    """Decimal/octal/hex loopback IPs, backslashes, and userinfo must be blocked."""
    assert normalize_hostname("0x7f.0.0.1") == "127.0.0.1"
    assert normalize_hostname("2130706433") == "127.0.0.1"

    blocked_urls = [
        "http://127.0.0.1/admin",
        "http://0x7f.0.0.1/",
        "http://0177.0.0.1/",
        "http://2130706433/",
        "https://localhost:3000/",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "https://user:pass@example.com/",
        "https://example.com\\@127.0.0.1/",
        "https://example.com#@127.0.0.1/",
        " https://example.com/",
        "ftp://example.com/file",
    ]
    for bad in blocked_urls:
        assert validate_url(bad) is False, f"Expected URL to fail safety check: {bad}"


def test_local_target_allowlist_works_for_dev_host_but_never_metadata() -> None:
    """Explicit allowlist permits localhost dev servers while refusing cloud metadata."""
    allowed = validate_url_syntax(
        "http://localhost:3000/blog",
        allow_local=True,
        local_targets="localhost:3000",
    )
    assert allowed == "http://localhost:3000/blog"

    # Wrong port fails
    with pytest.raises(URLSafetyError):
        validate_url_syntax(
            "http://localhost:8080/",
            allow_local=True,
            local_targets="localhost:3000",
        )

    # Metadata endpoint is NEVER allowlistable even if explicitly named
    with pytest.raises(URLSafetyError):
        validate_url_syntax(
            "http://169.254.169.254/latest",
            allow_local=True,
            local_targets="169.254.169.254",
        )


def test_validate_url_strict_blocks_dns_rebinding_to_private_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If DNS resolves to any private IP (even alongside a public one), reject it."""

    def fake_getaddrinfo_mixed(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", port)),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo_mixed)
    with pytest.raises(URLSafetyError):
        validate_url_strict("https://rebind.example.com/")


def test_validate_url_idna_and_invalid_ports() -> None:
    """IDNA domains normalize cleanly; invalid ports or empty inputs fail."""
    assert normalize_hostname("Bücher.example") == "xn--bcher-kva.example"
    assert validate_url("https://example.com:99999/") is False
    assert validate_url("") is False
    assert validate_url("https://example.com:443/path") is True


def test_validate_url_strict_returns_pinned_ipv4(monkeypatch: pytest.MonkeyPatch) -> None:
    """Public DNS resolution returns pinned IPv4 address."""

    def fake_getaddrinfo_public(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                6,
                "",
                ("2606:2800:220:1:248:1893:25c8:1946", port),
            ),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo_public)
    target = validate_url_strict("https://example.com:443/pricing")
    assert target.pinned_ip == "93.184.216.34"
    assert target.hostname == "example.com"
    assert target.port == 443
    assert is_same_origin("https://EXAMPLE.com:443/a", "https://example.com/b") is True
    assert is_same_origin("https://example.com/a", "http://example.com/a") is False
