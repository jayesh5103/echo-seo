"""RFC 9309 robots.txt parser, AI bot group inspector, and fetcher."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse, urlunparse

import httpx

from app.services.crawler.fetcher import safe_fetch

MAX_ROBOTS_BYTES = 1024 * 1024
_SITEMAP_RE = re.compile(r"^\s*sitemap\s*:\s*(\S+)", re.IGNORECASE)


@dataclass(frozen=True)
class RobotsRule:
    """Single Allow/Disallow directive under a robots.txt group."""

    directive: str  # "allow" | "disallow"
    pattern: str


@dataclass
class RobotsPolicy:
    """Parsed robots.txt state, status classification, and rule evaluator."""

    status: str  # "ok" | "unavailable_4xx" | "inconclusive" | "unreachable"
    http_status: int | None = None
    raw_text: str = ""
    groups: dict[str, list[RobotsRule]] = field(default_factory=dict)
    sitemaps: list[str] = field(default_factory=list)
    disallow_all_wildcard: bool = False
    error: str | None = None

    def is_allowed(self, user_agent: str, path: str = "/") -> bool | None:
        """Evaluate RFC 9309 longest-match allowance for `user_agent` on `path`.

        Returns `None` when `status` is `inconclusive` or `unreachable` (never guess allowed).
        """
        if self.status in ("inconclusive", "unreachable"):
            return None
        if self.status == "unavailable_4xx":
            return True

        ua_lower = user_agent.strip().lower()
        selected_rules: list[RobotsRule] | None = None

        # Exact or prefix token match (longest matching agent token wins; fallback to '*')
        best_token_len = -1
        for token, rules in self.groups.items():
            if token == "*":
                continue
            if token in ua_lower and len(token) > best_token_len:
                best_token_len = len(token)
                selected_rules = rules

        if selected_rules is None:
            selected_rules = self.groups.get("*", [])

        target_path = path if path.startswith("/") else f"/{path}"
        best_match_len = -1
        decision: bool = True

        for rule in selected_rules:
            if not rule.pattern:
                continue
            if _pattern_matches(rule.pattern, target_path):
                match_len = len(rule.pattern)
                if match_len > best_match_len or (
                    match_len == best_match_len and rule.directive == "allow"
                ):
                    best_match_len = match_len
                    decision = rule.directive == "allow"
        return decision


def _pattern_matches(pattern: str, path: str) -> bool:
    """Match RFC 9309 path wildcards `*` and end anchor `$`."""
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    escaped = re.escape(body).replace(r"\*", ".*")
    regex = f"^{escaped}$" if anchored else f"^{escaped}"
    return re.match(regex, path) is not None


def parse_robots_txt(raw_text: str, *, http_status: int = 200) -> RobotsPolicy:
    """Parse raw robots.txt body into normalized groups, rules, and sitemaps."""
    if raw_text.startswith("\ufeff"):
        raw_text = raw_text.lstrip("\ufeff")

    groups: dict[str, list[RobotsRule]] = {}
    sitemaps: list[str] = []
    seen_sitemaps: set[str] = set()
    active_agents: list[str] = []
    in_rules_section = False

    for raw_line in raw_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        sitemap_match = _SITEMAP_RE.match(line)
        if sitemap_match:
            sm_url = sitemap_match.group(1).strip()
            if sm_url and sm_url not in seen_sitemaps:
                seen_sitemaps.add(sm_url)
                sitemaps.append(sm_url)
            continue

        if ":" not in line:
            continue
        field_name, value = [part.strip() for part in line.split(":", 1)]
        key = field_name.lower()

        if key == "user-agent":
            agent = value.lower()
            if not agent:
                continue
            if in_rules_section:
                active_agents = [agent]
                in_rules_section = False
            else:
                active_agents.append(agent)
            groups.setdefault(agent, [])
        elif key in ("allow", "disallow") and active_agents:
            in_rules_section = True
            for agent in active_agents:
                groups.setdefault(agent, []).append(
                    RobotsRule(directive=key, pattern=value)
                )

    wildcard_rules = groups.get("*", [])
    disallow_all = False
    if wildcard_rules:
        has_root_disallow = any(
            r.directive == "disallow" and r.pattern == "/" for r in wildcard_rules
        )
        has_allow = any(r.directive == "allow" and r.pattern for r in wildcard_rules)
        disallow_all = has_root_disallow and not has_allow

    return RobotsPolicy(
        status="ok",
        http_status=http_status,
        raw_text=raw_text,
        groups=groups,
        sitemaps=sitemaps,
        disallow_all_wildcard=disallow_all,
    )


async def fetch_robots_policy(
    origin_url: str,
    *,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> RobotsPolicy:
    """Fetch and parse `/robots.txt` for an origin cleanly handling 4xx vs 429/5xx."""
    parsed = urlparse(origin_url)
    robots_url = urlunparse((parsed.scheme, parsed.netloc, "/robots.txt", "", "", ""))
    res = await safe_fetch(
        robots_url,
        max_bytes=MAX_ROBOTS_BYTES,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    if res.error or res.status_code is None:
        return RobotsPolicy(
            status="unreachable",
            http_status=res.status_code,
            error=res.error or "Failed to fetch robots.txt",
        )
    if res.status_code in (429, 500, 502, 503, 504) or res.waf_suspected:
        return RobotsPolicy(
            status="inconclusive",
            http_status=res.status_code,
            error=f"robots.txt returned {res.status_code}; crawl rules inconclusive",
        )
    if 400 <= res.status_code < 500:
        return RobotsPolicy(status="unavailable_4xx", http_status=res.status_code)
    return parse_robots_txt(res.text, http_status=res.status_code)
