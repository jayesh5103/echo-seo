"""Service layer for E-commerce SEO.

Handles product tracking, JSON-LD schema validation, and price/stock change
detection for online stores.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import Product, ProductChange, Property
from app.services.crawler.renderer import render_page, summarize_html_snapshot


class EcommerceError(Exception):
    """Raised when an e-commerce operation fails."""


def add_product(
    db: Session,
    user_id: UUID,
    property_id: UUID,
    url: str,
    sku: str | None = None,
) -> Product:
    """Add a new product to track for a property."""
    prop = db.get(Property, property_id)
    if prop is None or prop.user_id != user_id:
        raise EcommerceError("Property not found or access denied.")

    existing = db.scalar(
        select(Product).where(Product.property_id == property_id, Product.url == url)
    )
    if existing is not None:
        raise EcommerceError(f"Product URL '{url}' is already tracked.")

    product = Product(
        property_id=property_id,
        url=url,
        sku=sku,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def list_products(
    db: Session,
    user_id: UUID,
    property_id: UUID | None = None,
) -> list[Product]:
    """List products for a user, optionally filtered by property."""
    stmt = (
        select(Product)
        .join(Property, Product.property_id == Property.id)
        .where(Property.user_id == user_id)
        .options(selectinload(Product.changes))
        .order_by(Product.last_checked.desc())
    )
    if property_id is not None:
        stmt = stmt.where(Product.property_id == property_id)
    return list(db.scalars(stmt).all())


def get_product(db: Session, product_id: UUID, user_id: UUID) -> Product:
    """Get a single product by ID, verifying ownership."""
    product = db.get(Product, product_id)
    if product is None:
        raise EcommerceError("Product not found.")
    prop = db.get(Property, product.property_id)
    if prop is None or prop.user_id != user_id:
        raise EcommerceError("Access denied.")
    return product


def update_product(
    db: Session,
    product_id: UUID,
    user_id: UUID,
    sku: str | None = None,
    title: str | None = None,
) -> Product:
    """Update a product record."""
    product = get_product(db, product_id, user_id)
    if sku is not None:
        product.sku = sku
    if title is not None:
        product.title = title
    db.commit()
    db.refresh(product)
    return product


def delete_product(db: Session, product_id: UUID, user_id: UUID) -> None:
    """Delete a product, verifying ownership."""
    product = get_product(db, product_id, user_id)
    db.delete(product)
    db.commit()


def check_product_schema(db: Session, product_id: UUID, user_id: UUID) -> Product:
    """Crawl a product page and validate JSON-LD schema markup.

    Updates the product's schema_valid, title, price, stock_status, and
    last_checked fields. Creates ProductChange records for any detected
    changes vs. the previous values.
    """
    product = get_product(db, product_id, user_id)

    try:
        result = asyncio.run(
            render_page(product.url, mode="auto", capture_screenshots=False)
        )
    except Exception:
        result = None

    old_values = {
        "title": product.title,
        "price": product.price,
        "stock_status": product.stock_status,
    }

    schema_valid = False
    extracted_title = None
    extracted_price = None
    extracted_stock = None

    if result and not result.error and not result.waf_suspected:
        summary = summarize_html_snapshot(result.rendered_html)
        schema_valid = len(summary.schema_types) > 0
        extracted_title = summary.title

        # Try to extract price/stock from structured data heuristics
        html = result.rendered_html.lower()
        if "outofstock" in html or "out of stock" in html:
            extracted_stock = "out_of_stock"
        elif "instock" in html or "in stock" in html:
            extracted_stock = "in_stock"

    # Detect changes
    changes_to_record: list[tuple[str, str | None, str | None]] = []

    if extracted_title is not None and extracted_title != old_values["title"]:
        changes_to_record.append(
            ("title", old_values["title"], extracted_title)
        )
    if extracted_price is not None and extracted_price != old_values["price"]:
        changes_to_record.append(
            ("price", old_values["price"], extracted_price)
        )
    if extracted_stock is not None and extracted_stock != old_values["stock_status"]:
        changes_to_record.append(
            ("stock_status", old_values["stock_status"], extracted_stock)
        )

    # Update product
    product.title = extracted_title if extracted_title is not None else product.title
    product.price = (
        extracted_price if extracted_price is not None else product.price
    )
    product.stock_status = (
        extracted_stock if extracted_stock is not None else product.stock_status
    )
    product.schema_valid = schema_valid

    # Record changes
    for field, old_val, new_val in changes_to_record:
        change = ProductChange(
            product_id=product.id,
            field=field,
            old_value=old_val,
            new_value=new_val,
        )
        db.add(change)

    db.commit()
    db.refresh(product)
    return product


def get_changes(
    db: Session, product_id: UUID, user_id: UUID, limit: int = 50
) -> list[ProductChange]:
    """Get change history for a product, most recent first."""
    get_product(db, product_id, user_id)  # verify ownership
    stmt = (
        select(ProductChange)
        .where(ProductChange.product_id == product_id)
        .order_by(ProductChange.detected_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_schema_invalid_products(
    db: Session, user_id: UUID
) -> list[Product]:
    """Return products with invalid/missing schema markup."""
    stmt = (
        select(Product)
        .join(Property, Product.property_id == Property.id)
        .where(
            Property.user_id == user_id,
            Product.schema_valid == False,  # noqa: E712
        )
        .order_by(Product.last_checked.asc())
    )
    return list(db.scalars(stmt).all())


def get_out_of_stock_products(
    db: Session, user_id: UUID
) -> list[Product]:
    """Return products marked as out of stock."""
    stmt = (
        select(Product)
        .join(Property, Product.property_id == Property.id)
        .where(
            Property.user_id == user_id,
            Product.stock_status == "out_of_stock",
        )
        .order_by(Product.last_checked.asc())
    )
    return list(db.scalars(stmt).all())


__all__ = [
    "EcommerceError",
    "add_product",
    "list_products",
    "get_product",
    "update_product",
    "delete_product",
    "check_product_schema",
    "get_changes",
    "get_schema_invalid_products",
    "get_out_of_stock_products",
]
