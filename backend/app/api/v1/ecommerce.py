"""E-commerce SEO API endpoints.

All endpoints are tenant-scoped: users can only manage their own products.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.services.ecommerce import EcommerceError
from app.services.ecommerce.service import (
    add_product,
    check_product_schema,
    delete_product,
    get_changes,
    get_out_of_stock_products,
    get_product,
    get_schema_invalid_products,
    list_products,
    update_product,
)

router = APIRouter(prefix="/api/v1/ecommerce", tags=["ecommerce"])


@router.get("", response_model=list[dict[str, Any]])
def list_user_products(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    property_id: UUID | None = None,
) -> list[dict[str, Any]]:
    """List all products for the current user."""
    products = list_products(db, current_user.id, property_id=property_id)
    return [
        {
            "id": str(p.id),
            "property_id": str(p.property_id),
            "url": p.url,
            "sku": p.sku,
            "title": p.title,
            "price": p.price,
            "stock_status": p.stock_status,
            "schema_valid": p.schema_valid,
            "last_checked": p.last_checked.isoformat(),
        }
        for p in products
    ]


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
def create_product(
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a new product to track.

    Body: { "property_id": "...", "url": "...", "sku": "..." }
    """
    property_id = payload.get("property_id")
    url = payload.get("url", "").strip()
    sku = payload.get("sku")

    if not property_id or not url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="property_id and url are required",
        )
    try:
        property_uuid = UUID(property_id)
    except (ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid property_id",
        ) from None

    try:
        product = add_product(
            db, current_user.id, property_uuid, url=url, sku=sku
        )
    except EcommerceError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(product.id),
        "property_id": str(product.property_id),
        "url": product.url,
        "sku": product.sku,
        "title": product.title,
        "price": product.price,
        "stock_status": product.stock_status,
        "schema_valid": product.schema_valid,
        "last_checked": product.last_checked.isoformat(),
    }


@router.get("/{product_id}", response_model=dict[str, Any])
def get_product_endpoint(
    product_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get a single product by ID."""
    try:
        product = get_product(db, product_id, current_user.id)
    except EcommerceError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(product.id),
        "property_id": str(product.property_id),
        "url": product.url,
        "sku": product.sku,
        "title": product.title,
        "price": product.price,
        "stock_status": product.stock_status,
        "schema_valid": product.schema_valid,
        "last_checked": product.last_checked.isoformat(),
    }


@router.patch("/{product_id}", response_model=dict[str, Any])
def update_product_endpoint(
    product_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Update a product record."""
    try:
        product = update_product(
            db,
            product_id,
            current_user.id,
            sku=payload.get("sku"),
            title=payload.get("title"),
        )
    except EcommerceError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(product.id),
        "sku": product.sku,
        "title": product.title,
    }


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_product(
    product_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a product, verifying ownership."""
    try:
        delete_product(db, product_id, current_user.id)
    except EcommerceError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "/{product_id}/check-schema",
    response_model=dict[str, Any],
)
def check_product_schema_endpoint(
    product_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Crawl a product page and validate JSON-LD schema markup."""
    try:
        product = check_product_schema(db, product_id, current_user.id)
    except EcommerceError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(product.id),
        "url": product.url,
        "schema_valid": product.schema_valid,
        "title": product.title,
        "price": product.price,
        "stock_status": product.stock_status,
        "last_checked": product.last_checked.isoformat(),
    }


@router.get("/{product_id}/changes", response_model=list[dict[str, Any]])
def get_product_changes(
    product_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    """Get change history for a product."""
    try:
        get_product(db, product_id, current_user.id)
    except EcommerceError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    changes = get_changes(db, product_id, current_user.id, limit=limit)
    return [
        {
            "id": str(c.id),
            "field": c.field,
            "old_value": c.old_value,
            "new_value": c.new_value,
            "detected_at": c.detected_at.isoformat(),
        }
        for c in changes
    ]


@router.get("/schema-invalid", response_model=list[dict[str, Any]])
def get_schema_invalid_products_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Return products with invalid/missing schema markup."""
    products = get_schema_invalid_products(db, current_user.id)
    return [
        {
            "id": str(p.id),
            "property_id": str(p.property_id),
            "url": p.url,
            "sku": p.sku,
            "title": p.title,
            "last_checked": p.last_checked.isoformat(),
        }
        for p in products
    ]


@router.get("/out-of-stock", response_model=list[dict[str, Any]])
def get_out_of_stock_products_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Return products marked as out of stock."""
    products = get_out_of_stock_products(db, current_user.id)
    return [
        {
            "id": str(p.id),
            "property_id": str(p.property_id),
            "url": p.url,
            "sku": p.sku,
            "title": p.title,
            "price": p.price,
            "last_checked": p.last_checked.isoformat(),
        }
        for p in products
    ]
