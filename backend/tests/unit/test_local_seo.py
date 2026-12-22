"""Unit tests for Local SEO service."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.models import LocalBusiness, User
from app.services.local_seo import LocalSEOError
from app.services.local_seo.service import (
    add_citation,
    add_local_business,
    add_ranking,
    delete_local_business,
    get_citations,
    get_local_business,
    get_nap_consistency_summary,
    get_rankings,
    list_local_businesses,
    update_local_business,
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


def test_add_and_list_local_businesses() -> None:
    """Local businesses can be added and listed for a user."""
    with _memory_session() as db:
        user = _create_user(db)

        biz1 = add_local_business(
            db, user.id, "Acme Plumbing", category="Plumber",
            address="123 Main St", phone="555-1234",
        )
        biz2 = add_local_business(
            db, user.id, "Joe's Coffee", category="Coffee Shop",
            address="456 Oak Ave", phone="555-5678",
        )

        businesses = list_local_businesses(db, user.id)
        assert len(businesses) == 2
        names = {b.business_name for b in businesses}
        assert names == {"Acme Plumbing", "Joe's Coffee"}


def test_duplicate_business_name_rejected() -> None:
    """Adding the same business name twice raises LocalSEOError."""
    with _memory_session() as db:
        user = _create_user(db)
        add_local_business(db, user.id, "Acme Plumbing")

        with pytest.raises(LocalSEOError, match="already tracked"):
            add_local_business(db, user.id, "Acme Plumbing")


def test_get_local_business_verifies_ownership() -> None:
    """get_local_business raises LocalSEOError for wrong user."""
    with _memory_session() as db:
        user1 = _create_user(db)
        user2 = _create_user(db)
        biz = add_local_business(db, user1.id, "Acme Plumbing")

        assert get_local_business(db, biz.id, user1.id) == biz

        with pytest.raises(LocalSEOError, match="Access denied"):
            get_local_business(db, biz.id, user2.id)


def test_delete_local_business() -> None:
    """Local businesses can be deleted."""
    with _memory_session() as db:
        user = _create_user(db)
        biz = add_local_business(db, user.id, "Acme Plumbing")

        delete_local_business(db, biz.id, user.id)
        businesses = list_local_businesses(db, user.id)
        assert len(businesses) == 0


def test_update_local_business() -> None:
    """Local businesses can be updated."""
    with _memory_session() as db:
        user = _create_user(db)
        biz = add_local_business(db, user.id, "Acme Plumbing", phone="555-1234")

        updated = update_local_business(
            db, biz.id, user.id,
            phone="555-9999",
            rating=4.5,
            review_count=120,
        )
        assert updated.phone == "555-9999"
        assert updated.rating == 4.5
        assert updated.review_count == 120


def test_add_citation() -> None:
    """Citations can be added to a local business."""
    with _memory_session() as db:
        user = _create_user(db)
        biz = add_local_business(db, user.id, "Acme Plumbing")

        citation = add_citation(
            db, biz.id, user.id,
            directory="Yelp",
            url="https://yelp.com/biz/acme",
            business_name_on_listing="Acme Plumbing",
            address_on_listing="123 Main St",
            phone_on_listing="555-1234",
            status="consistent",
        )
        assert citation.directory == "Yelp"
        assert citation.status == "consistent"

        citations = get_citations(db, biz.id, user.id)
        assert len(citations) == 1
        assert citations[0].directory == "Yelp"


def test_citation_upsert() -> None:
    """Re-adding a citation for the same directory updates it."""
    with _memory_session() as db:
        user = _create_user(db)
        biz = add_local_business(db, user.id, "Acme Plumbing")

        add_citation(
            db, biz.id, user.id,
            directory="Yelp", status="consistent",
        )
        updated = add_citation(
            db, biz.id, user.id,
            directory="Yelp", status="inconsistent",
            notes="Phone mismatch",
        )
        assert updated.status == "inconsistent"
        assert updated.notes == "Phone mismatch"

        citations = get_citations(db, biz.id, user.id)
        assert len(citations) == 1  # no duplicate


def test_add_ranking() -> None:
    """Rankings can be added to a local business."""
    with _memory_session() as db:
        user = _create_user(db)
        biz = add_local_business(db, user.id, "Acme Plumbing")

        ranking = add_ranking(
            db, biz.id, user.id,
            keyword="plumber near me",
            map_pack_position=3,
            organic_position=None,
        )
        assert ranking.keyword == "plumber near me"
        assert ranking.map_pack_position == 3

        rankings = get_rankings(db, biz.id, user.id)
        assert len(rankings) == 1
        assert rankings[0].map_pack_position == 3


def test_nap_consistency_summary() -> None:
    """NAP consistency summary returns correct counts."""
    with _memory_session() as db:
        user = _create_user(db)
        biz = add_local_business(db, user.id, "Acme Plumbing")

        add_citation(db, biz.id, user.id, directory="Yelp", status="consistent")
        add_citation(db, biz.id, user.id, directory="Google", status="consistent")
        add_citation(db, biz.id, user.id, directory="Facebook", status="inconsistent")
        add_citation(db, biz.id, user.id, directory="YellowPages", status="missing")

        summary = get_nap_consistency_summary(db, biz.id, user.id)
        assert summary["total_citations"] == 4
        assert summary["consistent"] == 2
        assert summary["inconsistent"] == 1
        assert summary["missing"] == 1
        assert summary["consistency_pct"] == 50.0
