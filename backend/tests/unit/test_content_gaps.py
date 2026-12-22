"""Unit tests for Content Gap Analysis service."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.models import Competitor, CompetitorKeywordGap, ContentGap, User
from app.services.content_gaps import ContentGapError
from app.services.content_gaps.service import (
    add_content_gap,
    delete_content_gap,
    generate_brief_from_gap,
    get_content_gap,
    import_competitor_gaps,
    list_content_gaps,
    update_content_gap,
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


def test_add_and_list_content_gaps() -> None:
    """Content gaps can be added and listed for a user."""
    with _memory_session() as db:
        user = _create_user(db)

        gap1 = add_content_gap(db, user.id, "running shoes")
        gap2 = add_content_gap(db, user.id, "best coffee maker")

        gaps = list_content_gaps(db, user.id)
        assert len(gaps) == 2
        keywords = {g.keyword for g in gaps}
        assert keywords == {"running shoes", "best coffee maker"}


def test_duplicate_keyword_rejected() -> None:
    """Adding the same keyword twice raises ContentGapError."""
    with _memory_session() as db:
        user = _create_user(db)
        add_content_gap(db, user.id, "running shoes")

        with pytest.raises(ContentGapError, match="already tracked"):
            add_content_gap(db, user.id, "RUNNING SHOES")


def test_keyword_normalization() -> None:
    """Keywords are normalized to lowercase and stripped."""
    with _memory_session() as db:
        user = _create_user(db)
        gap = add_content_gap(db, user.id, "  Best Coffee Maker  ")
        assert gap.keyword == "best coffee maker"


def test_get_content_gap_verifies_ownership() -> None:
    """get_content_gap raises ContentGapError for wrong user."""
    with _memory_session() as db:
        user1 = _create_user(db)
        user2 = _create_user(db)
        gap = add_content_gap(db, user1.id, "running shoes")

        assert get_content_gap(db, gap.id, user1.id) == gap

        with pytest.raises(ContentGapError, match="Access denied"):
            get_content_gap(db, gap.id, user2.id)


def test_delete_content_gap() -> None:
    """Content gaps can be deleted."""
    with _memory_session() as db:
        user = _create_user(db)
        gap = add_content_gap(db, user.id, "running shoes")

        delete_content_gap(db, gap.id, user.id)
        gaps = list_content_gaps(db, user.id)
        assert len(gaps) == 0


def test_update_content_gap() -> None:
    """Content gaps can be updated."""
    with _memory_session() as db:
        user = _create_user(db)
        gap = add_content_gap(db, user.id, "running shoes")

        updated = update_content_gap(
            db, gap.id, user.id,
            competitor_position=3,
            our_position=12,
            status="in_progress",
        )
        assert updated.competitor_position == 3
        assert updated.our_position == 12
        assert updated.status == "in_progress"


def test_import_competitor_gaps() -> None:
    """Importing competitor gaps creates ContentGap records."""
    with _memory_session() as db:
        user = _create_user(db)
        comp = Competitor(user_id=user.id, name="Rival Store", domain="rival.com")
        db.add(comp)
        db.flush()

        cg = CompetitorKeywordGap(
            competitor_id=comp.id,
            keyword="running shoes",
            competitor_position=1,
            our_position=None,
            status="identified",
        )
        db.add(cg)
        db.commit()

        created = import_competitor_gaps(db, user.id, comp.id)
        assert len(created) == 1
        assert created[0].keyword == "running shoes"
        assert created[0].competitor_position == 1

        # Re-importing should not create duplicates
        created_again = import_competitor_gaps(db, user.id, comp.id)
        assert len(created_again) == 0


def test_filter_gaps_by_status() -> None:
    """Content gaps can be filtered by status."""
    with _memory_session() as db:
        user = _create_user(db)
        add_content_gap(db, user.id, "keyword one", status="identified")
        add_content_gap(db, user.id, "keyword two", status="in_progress")
        add_content_gap(db, user.id, "keyword three", status="published")

        identified = list_content_gaps(db, user.id, status="identified")
        assert len(identified) == 1
        assert identified[0].keyword == "keyword one"

        all_gaps = list_content_gaps(db, user.id)
        assert len(all_gaps) == 3
