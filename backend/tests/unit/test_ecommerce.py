"""Unit tests for E-commerce SEO service."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.models import Property, User
from app.services.ecommerce import EcommerceError
from app.services.ecommerce.service import (
    add_product,
    delete_product,
    get_product,
    list_products,
    update_product,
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


def _create_property(db: Session, user_id, root_url="https://example.com") -> Property:
    from urllib.parse import urlparse
    domain = urlparse(root_url).netloc or root_url
    prop = Property(
        user_id=user_id,
        name="Test Store",
        root_url=root_url,
        normalized_domain=domain,
        asset_type="ecommerce",
    )
    db.add(prop)
    db.flush()
    return prop


def test_add_and_list_products() -> None:
    """Products can be added and listed for a user."""
    with _memory_session() as db:
        user = _create_user(db)
        prop = _create_property(db, user.id)

        p1 = add_product(db, user.id, prop.id, "https://example.com/product-a", sku="SKU-A")
        p2 = add_product(db, user.id, prop.id, "https://example.com/product-b", sku="SKU-B")

        products = list_products(db, user.id)
        assert len(products) == 2
        urls = {p.url for p in products}
        assert urls == {"https://example.com/product-a", "https://example.com/product-b"}


def test_duplicate_url_rejected() -> None:
    """Adding the same product URL twice raises EcommerceError."""
    with _memory_session() as db:
        user = _create_user(db)
        prop = _create_property(db, user.id)
        add_product(db, user.id, prop.id, "https://example.com/product-a")

        with pytest.raises(EcommerceError, match="already tracked"):
            add_product(db, user.id, prop.id, "https://example.com/product-a")


def test_get_product_verifies_ownership() -> None:
    """get_product raises EcommerceError for wrong user."""
    with _memory_session() as db:
        user1 = _create_user(db)
        user2 = _create_user(db)
        prop = _create_property(db, user1.id)
        product = add_product(db, user1.id, prop.id, "https://example.com/product-a")

        assert get_product(db, product.id, user1.id) == product

        with pytest.raises(EcommerceError, match="Access denied"):
            get_product(db, product.id, user2.id)


def test_delete_product() -> None:
    """Products can be deleted."""
    with _memory_session() as db:
        user = _create_user(db)
        prop = _create_property(db, user.id)
        product = add_product(db, user.id, prop.id, "https://example.com/product-a")

        delete_product(db, product.id, user.id)
        products = list_products(db, user.id)
        assert len(products) == 0


def test_update_product() -> None:
    """Products can be updated."""
    with _memory_session() as db:
        user = _create_user(db)
        prop = _create_property(db, user.id)
        product = add_product(db, user.id, prop.id, "https://example.com/product-a", sku="SKU-A")

        updated = update_product(db, product.id, user.id, sku="SKU-B", title="New Title")
        assert updated.sku == "SKU-B"
        assert updated.title == "New Title"


def test_filter_products_by_property() -> None:
    """Products can be filtered by property."""
    with _memory_session() as db:
        user = _create_user(db)
        prop1 = _create_property(db, user.id, "https://store1.com")
        prop2 = _create_property(db, user.id, "https://store2.com")

        add_product(db, user.id, prop1.id, "https://store1.com/product-a")
        add_product(db, user.id, prop2.id, "https://store2.com/product-b")

        products = list_products(db, user.id, property_id=prop1.id)
        assert len(products) == 1
        assert products[0].url == "https://store1.com/product-a"
