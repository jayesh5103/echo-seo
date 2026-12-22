"""Unit tests for Competitor Intelligence service."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.models import Competitor, User
from app.services.competitor import CompetitorError
from app.services.competitor.service import (
    add_competitor,
    crawl_competitor,
    delete_competitor,
    get_competitor,
    get_keyword_gaps,
    get_snapshots,
    list_competitors,
    upsert_keyword_gap,
)


def _memory_session() -> Session:
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def _create_user(db: Session, email: str | None = None) -> User:
    user = User(
        email=email or f"test{uuid4().hex[:8]}@example.com",
        full_name="Test User",
        password_hash="hash",
    )
    db.add(user)
    db.flush()
    return user


def test_add_and_list_competitors() -> None:
    """Competitors can be added and listed for a user."""
    with _memory_session() as db:
        user = _create_user(db)

        comp1 = add_competitor(db, user.id, "Example Store", "example.com")
        comp2 = add_competitor(db, user.id, "Shop Rivals", "shoprivals.com")

        competitors = list_competitors(db, user.id)
        assert len(competitors) == 2
        domains = {c.domain for c in competitors}
        assert domains == {"example.com", "shoprivals.com"}
        assert comp1.id == competitors[0].id or comp1.id == competitors[1].id


def test_duplicate_domain_rejected() -> None:
    """Adding the same domain twice for the same user raises CompetitorError."""
    with _memory_session() as db:
        user = _create_user(db)
        add_competitor(db, user.id, "Store", "example.com")

        with pytest.raises(CompetitorError, match="already tracked"):
            add_competitor(db, user.id, "Store Again", "example.com")


def test_domain_normalization() -> None:
    """Domains are normalized (protocol, www, trailing slash stripped)."""
    with _memory_session() as db:
        user = _create_user(db)
        comp = add_competitor(db, user.id, "Store", "https://www.example.com/")
        assert comp.domain == "example.com"


def test_get_competitor_verifies_ownership() -> None:
    """get_competitor raises CompetitorError for wrong user."""
    with _memory_session() as db:
        user1 = _create_user(db)
        user2 = _create_user(db)
        comp = add_competitor(db, user1.id, "Store", "example.com")

        # Owner can access
        assert get_competitor(db, comp.id, user1.id) == comp

        # Non-owner gets access denied
        with pytest.raises(CompetitorError, match="Access denied"):
            get_competitor(db, comp.id, user2.id)


def test_delete_competitor() -> None:
    """Competitors can be deleted."""
    with _memory_session() as db:
        user = _create_user(db)
        comp = add_competitor(db, user.id, "Store", "example.com")

        delete_competitor(db, comp.id, user.id)
        competitors = list_competitors(db, user.id)
        assert len(competitors) == 0


def test_crawl_competitor_creates_snapshot() -> None:
    """crawl_competitor creates a CompetitorSnapshot."""
    with _memory_session() as db:
        user = _create_user(db)
        comp = add_competitor(db, user.id, "Store", "example.com")

        snapshot = crawl_competitor(db, comp.id)
        assert snapshot.competitor_id == comp.id
        # Snapshot was created with whatever data the renderer extracted
        assert snapshot.word_count >= 0
        assert snapshot.has_schema is False

        snapshots = get_snapshots(db, comp.id)
        assert len(snapshots) == 1


def test_keyword_gaps_crud() -> None:
    """Keyword gaps can be added and retrieved."""
    with _memory_session() as db:
        user = _create_user(db)
        comp = add_competitor(db, user.id, "Store", "example.com")

        # Initially no gaps
        gaps = get_keyword_gaps(db, comp.id)
        assert len(gaps) == 0

        # Add a gap
        gap = upsert_keyword_gap(
            db, comp.id, "running shoes", competitor_position=3, our_position=None
        )
        assert gap.keyword == "running shoes"
        assert gap.competitor_position == 3
        assert gap.our_position is None
        assert gap.status == "identified"

        # Retrieve gaps
        gaps = get_keyword_gaps(db, comp.id)
        assert len(gaps) == 1
        assert gaps[0].keyword == "running shoes"

        # Update the gap
        updated = upsert_keyword_gap(
            db, comp.id, "running shoes", our_position=8, status="in_progress"
        )
        assert updated.our_position == 8
        assert updated.status == "in_progress"

        # Still only one gap (upsert)
        gaps = get_keyword_gaps(db, comp.id)
        assert len(gaps) == 1
