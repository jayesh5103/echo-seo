"""Unit & API integration tests for Blog Studio (Module 4.1)."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, reset_engine
from app.main import create_app
from app.services.blog.clusterer import build_keyword_cluster, generate_content_brief
from app.services.blog.eeat_scorer import evaluate_draft
from app.services.blog.humanizer import humanize_draft


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_blog.db"
    monkeypatch.setenv("ECHO_DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("ECHO_ENV", "test")
    get_settings.cache_clear()
    reset_engine()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(engine)
    engine.dispose()

    app = create_app()
    with TestClient(app) as client:
        yield client

    reset_engine()
    get_settings.cache_clear()


def test_humanizer_preserves_emoji_zwj_and_strips_watermarks() -> None:
    emoji_zwj = "\U0001f469\u200d\U0001f4bb"  # woman technologist
    raw = (
        f"It is important to note that {emoji_zwj} engineers\u200b\ufeff\u202e "
        "should delve into\U000e0041 EchoSEO to leverage seamless\u200c audits."
    )
    res = humanize_draft(raw)
    assert emoji_zwj in res.cleaned_text
    assert "\u200b" not in res.cleaned_text
    assert "\ufeff" not in res.cleaned_text
    assert "\u202e" not in res.cleaned_text
    assert "\U000e0041" not in res.cleaned_text
    assert "explore" in res.cleaned_text
    assert "use" in res.cleaned_text
    assert res.watermarks_removed >= 4
    assert res.cliches_replaced >= 3


def test_eeat_scorer_and_pre_publish_gate() -> None:
    intro_45w = " ".join(["EchoSEO measures technical search and WCAG compliance accurately."] * 6)
    body = f"""{intro_45w}

## What is technical SEO auditing?

We audited 50 sites and measured a 42% lift in indexation ([guide](/docs/seo),
[wcag](/docs/wcag)) referencing https://schema.org.

- Step 1: Check canonicals
- Step 2: Validate JSON-LD

![Audit dashboard](/img/dash.webp)
"""
    res = evaluate_draft(
        title="Complete Technical SEO & WCAG 2.2 Guide",
        markdown_body=body,
        meta_description=(
            "Learn how engineering teams audit classic SEO, AEO, GEO, and WCAG 2.2 "
            "accessibility with deterministic verification checks."
        ),
        author_name="Jayesh",
        target_keyword="SEO",
        target_url="https://example.com/blog/seo-wcag-guide",
    )
    assert res["eeat_score"] == 100.0
    assert res["aeo_readiness_score"] == 100.0
    assert res["ready_to_publish"] is True
    assert res["unconfirmed_facts"] == []


def test_keyword_cluster_null_precision_and_cannibalization() -> None:
    cluster = build_keyword_cluster(
        seed_keyword="wcag contrast checker",
        gsc_queries=[
            {"query_text": "wcag contrast ratio guide", "impressions": 400, "position": 6.2}
        ],
        existing_pages=[
            {"url": "https://example.com/wcag-contrast", "title": "WCAG Contrast Checker"},
            {"url": "https://example.com/blog/wcag-contrast-tool", "title": "WCAG Contrast Tool"},
        ],
    )
    assert len(cluster["cannibalization_warnings"]) == 1
    for spoke in cluster["spokes"]:
        assert spoke["search_volume"] is None
        assert spoke["keyword_difficulty"] is None

    brief = generate_content_brief(target_keyword="wcag contrast checker")
    assert len(brief["outline"]) >= 4
    assert "TO CONFIRM" in brief["recommended_jsonld"]


def test_blog_studio_api_endpoints(api_client: TestClient) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "blog@example.com", "full_name": "Blogger", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    prop_res = api_client.post(
        "/api/v1/properties",
        headers=headers,
        json={"name": "Tech Blog", "root_url": "https://example.com", "asset_type": "blog"},
    )
    prop_id = prop_res.json()["id"]

    cl_res = api_client.post(
        "/api/v1/blog/clusters",
        headers=headers,
        json={"property_id": prop_id, "seed_keyword": "answer engine optimization"},
    )
    assert cl_res.status_code == 201
    cluster_id = cl_res.json()["id"]

    brief_res = api_client.post(
        "/api/v1/blog/brief",
        headers=headers,
        json={"property_id": prop_id, "target_keyword": "answer engine optimization"},
    )
    assert brief_res.status_code == 200
    assert brief_res.json()["target_keyword"] == "answer engine optimization"

    draft_res = api_client.post(
        "/api/v1/blog/drafts",
        headers=headers,
        json={
            "property_id": prop_id,
            "cluster_id": cluster_id,
            "title": "Answer Engine Optimization Complete Guide",
            "target_keyword": "answer engine optimization",
            "markdown_body": "## What is AEO?\n\nAEO structures direct answers cleanly.",
        },
    )
    assert draft_res.status_code == 201
    draft_id = draft_res.json()["id"]

    upd_res = api_client.patch(
        f"/api/v1/blog/drafts/{draft_id}",
        headers=headers,
        json={"status": "review"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["status"] == "review"

    hum_res = api_client.post(
        "/api/v1/blog/humanize",
        headers=headers,
        json={"text": "Delve into\u200b this guide."},
    )
    assert hum_res.status_code == 200
    assert hum_res.json()["watermarks_removed"] == 1
    assert "explore" in hum_res.json()["cleaned_text"].lower()

    assert api_client.delete(f"/api/v1/blog/drafts/{draft_id}", headers=headers).status_code == 204
