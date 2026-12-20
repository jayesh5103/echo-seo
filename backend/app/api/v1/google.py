"""Google OAuth2 PKCE, Service Account, GSC, GA4, and PSI/CrUX endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import (
    Ga4MetricDaily,
    GoogleConnection,
    GscMetricDaily,
    Property,
    User,
)
from app.schemas.google import (
    ApiKeyCreateRequest,
    Ga4AnalyticsSummaryResponse,
    Ga4MetricRowResponse,
    Ga4SyncRequest,
    GoogleConnectionResponse,
    GscAnalyticsSummaryResponse,
    GscInspectRequest,
    GscMetricRowResponse,
    GscSyncRequest,
    OAuthStartResponse,
    ServiceAccountCreateRequest,
)
from app.services.google.crux_client import CruxApiError, query_crux_history
from app.services.google.ga4_client import (
    GA4_AI_CHANNEL_CAVEAT,
    Ga4ApiError,
    build_landing_page_correlation,
    is_ga4_cache_fresh,
    list_ga4_properties,
    persist_ga4_daily_rows,
    run_ga4_report,
)
from app.services.google.gsc_client import (
    GscApiError,
    check_gsc_logging_caveat,
    detect_quick_wins,
    inspect_gsc_url,
    is_gsc_cache_fresh,
    list_gsc_sitemaps,
    list_gsc_sites,
    persist_gsc_daily_rows,
    query_search_analytics,
)
from app.services.google.oauth import (
    GA4_READONLY_SCOPE,
    GSC_READONLY_SCOPE,
    GoogleAuthError,
    build_oauth_authorization_url,
    decrypt_connection_credentials,
    detect_credential_tier,
    encrypt_connection_credentials,
    exchange_oauth_code,
    get_valid_access_token,
    validate_service_account_json,
    verify_oauth_state,
)
from app.services.google.psi_client import PsiApiError, run_pagespeed_insights

router = APIRouter(prefix="/api/v1/google", tags=["google"])


def _get_owned_connection(
    db: Session, user: User, connection_id: uuid.UUID
) -> GoogleConnection:
    conn = db.scalar(
        select(GoogleConnection).where(
            GoogleConnection.id == connection_id,
            GoogleConnection.user_id == user.id,
        )
    )
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Google connection not found",
        )
    return conn


@router.get("/connections", response_model=list[GoogleConnectionResponse])
def list_connections(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[GoogleConnectionResponse]:
    """List the user's Google connections (never leaks tokens or secrets)."""
    rows = db.scalars(
        select(GoogleConnection)
        .where(GoogleConnection.user_id == current_user.id)
        .order_by(GoogleConnection.updated_at.desc())
    ).all()
    return [GoogleConnectionResponse.model_validate(r) for r in rows]


@router.post("/oauth/start", response_model=OAuthStartResponse)
def oauth_start(
    current_user: Annotated[User, Depends(get_current_user)],
    property_id: uuid.UUID | None = None,
) -> OAuthStartResponse:
    """Begin Google OAuth 2.0 PKCE flow with least-privilege readonly scopes."""
    try:
        auth_url, state_token = build_oauth_authorization_url(
            user_id=current_user.id,
            property_id=property_id,
        )
    except GoogleAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return OAuthStartResponse(authorization_url=auth_url, state=state_token)


@router.get("/oauth/callback", response_model=GoogleConnectionResponse)
async def oauth_callback(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    state: str = Query(...),
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
) -> GoogleConnectionResponse:
    """Verify CSRF state, exchange PKCE code, and persist AES-256-GCM encrypted tokens."""
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Google connection cancelled. Audits still run in full crawl mode "
                "without GSC/GA4."
            ),
        )
    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing authorization code from Google callback",
        )

    try:
        state_payload = verify_oauth_state(state, current_user.id)
        token_bundle = await exchange_oauth_code(
            code=code, code_verifier=str(state_payload["cv"])
        )
    except GoogleAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    scopes = token_bundle["scopes_granted"] or list(state_payload.get("scopes") or [])
    tier = detect_credential_tier("oauth2", scopes)
    encrypted = encrypt_connection_credentials(
        current_user.id,
        {
            "access_token": token_bundle["access_token"],
            "refresh_token": token_bundle["refresh_token"],
            "expires_at": token_bundle["expires_at"],
        },
    )

    conn = GoogleConnection(
        user_id=current_user.id,
        google_email=token_bundle.get("google_email"),
        auth_mode="oauth2",
        encrypted_credentials=encrypted,
        scopes_granted=scopes,
        credential_tier=tier,
        status="active",
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)

    pid_raw = state_payload.get("pid")
    if isinstance(pid_raw, str):
        try:
            prop = db.scalar(
                select(Property).where(
                    Property.id == uuid.UUID(pid_raw),
                    Property.user_id == current_user.id,
                )
            )
            if prop is not None:
                prop.google_connection_id = conn.id
                db.commit()
        except ValueError:
            pass

    return GoogleConnectionResponse.model_validate(conn)


@router.post(
    "/service-account",
    response_model=GoogleConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def store_service_account(
    payload: ServiceAccountCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GoogleConnectionResponse:
    """Validate and encrypt a Google Service Account JSON payload."""
    try:
        sa_data = validate_service_account_json(payload.service_account_json)
    except GoogleAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    scopes = payload.scopes or [GSC_READONLY_SCOPE, GA4_READONLY_SCOPE]
    tier = detect_credential_tier("service_account", scopes)
    encrypted = encrypt_connection_credentials(current_user.id, sa_data)

    conn = GoogleConnection(
        user_id=current_user.id,
        google_email=str(sa_data["client_email"]),
        auth_mode="service_account",
        encrypted_credentials=encrypted,
        scopes_granted=scopes,
        credential_tier=tier,
        status="active",
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return GoogleConnectionResponse.model_validate(conn)


@router.post(
    "/api-key",
    response_model=GoogleConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def store_api_key(
    payload: ApiKeyCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GoogleConnectionResponse:
    """Encrypt and store a Tier 0 Google API Key (PSI v5 / CrUX)."""
    encrypted = encrypt_connection_credentials(
        current_user.id,
        {"api_key": payload.api_key.strip(), "label": payload.label},
    )
    conn = GoogleConnection(
        user_id=current_user.id,
        google_email=payload.label,
        auth_mode="api_key_only",
        encrypted_credentials=encrypted,
        scopes_granted=[],
        credential_tier=0,
        status="active",
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return GoogleConnectionResponse.model_validate(conn)


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_connection(
    connection_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete an owned Google credential vault entry."""
    conn = _get_owned_connection(db, current_user, connection_id)
    db.delete(conn)
    db.commit()


def _resolve_property_and_connection(
    db: Session, user: User, property_id: uuid.UUID, *, min_tier: int = 1
) -> tuple[Property, GoogleConnection]:
    prop = db.scalar(
        select(Property).where(Property.id == property_id, Property.user_id == user.id)
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found")

    conn: GoogleConnection | None = None
    if prop.google_connection_id:
        conn = db.scalar(
            select(GoogleConnection).where(
                GoogleConnection.id == prop.google_connection_id,
                GoogleConnection.user_id == user.id,
            )
        )
    if conn is None:
        conn = db.scalar(
            select(GoogleConnection)
            .where(
                GoogleConnection.user_id == user.id,
                GoogleConnection.credential_tier >= min_tier,
                GoogleConnection.status == "active",
            )
            .order_by(GoogleConnection.credential_tier.desc())
            .limit(1)
        )
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active Google connection with sufficient permissions found",
        )
    return prop, conn


@router.get("/gsc/sites")
async def gsc_list_sites(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    connection_id: uuid.UUID | None = None,
) -> list[dict[str, str]]:
    """List verified Search Console sites for an active Google connection."""
    if connection_id:
        conn = _get_owned_connection(db, current_user, connection_id)
    else:
        conn_row = db.scalar(
            select(GoogleConnection)
            .where(
                GoogleConnection.user_id == current_user.id,
                GoogleConnection.credential_tier >= 1,
                GoogleConnection.status == "active",
            )
            .limit(1)
        )
        if conn_row is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Connect Google Search Console first",
            )
        conn = conn_row

    try:
        token = await get_valid_access_token(db, conn)
        return await list_gsc_sites(token)
    except (GoogleAuthError, GscApiError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/gsc/sync", response_model=GscAnalyticsSummaryResponse)
async def gsc_sync(
    payload: GscSyncRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GscAnalyticsSummaryResponse:
    """Sync GSC search analytics (respecting 6h TTL cache unless force_refresh=True)."""
    prop, conn = _resolve_property_and_connection(db, current_user, payload.property_id, min_tier=1)
    if not prop.gsc_property_uri:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Property does not have a bound gsc_property_uri",
        )

    end_dt = datetime.now(UTC).date()
    start_dt = end_dt - timedelta(days=payload.days)
    totals: dict[str, float] = {"clicks": 0.0, "impressions": 0.0, "ctr": 0.0, "position": 0.0}

    if payload.force_refresh or not is_gsc_cache_fresh(db, prop.id):
        try:
            token = await get_valid_access_token(db, conn)
            api_res = await query_search_analytics(
                token,
                prop.gsc_property_uri,
                start_date=start_dt,
                end_date=end_dt,
                dimensions=["date", "query", "page"],
            )
        except (GoogleAuthError, GscApiError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
            ) from exc

        totals = api_res["totals"]
        persist_gsc_daily_rows(
            db,
            prop.id,
            api_res["rows"],
            start_date=start_dt,
            end_date=end_dt,
            dimensions=api_res["dimensions"],
        )

    cached_rows = db.scalars(
        select(GscMetricDaily)
        .where(
            GscMetricDaily.property_id == prop.id,
            GscMetricDaily.metric_date >= start_dt,
            GscMetricDaily.metric_date <= end_dt,
        )
        .order_by(GscMetricDaily.impressions.desc())
    ).all()

    if totals["impressions"] == 0.0 and cached_rows:
        tot_clicks = sum(r.clicks for r in cached_rows)
        tot_imps = sum(r.impressions for r in cached_rows)
        totals = {
            "clicks": float(tot_clicks),
            "impressions": float(tot_imps),
            "ctr": round(tot_clicks / tot_imps, 4) if tot_imps else 0.0,
            "position": round(sum(r.position for r in cached_rows) / len(cached_rows), 2),
        }

    row_dicts = [
        {
            "query_text": r.query_text,
            "page_url": r.page_url,
            "clicks": r.clicks,
            "impressions": r.impressions,
            "ctr": r.ctr,
            "position": r.position,
        }
        for r in cached_rows
    ]
    return GscAnalyticsSummaryResponse(
        property_id=prop.id,
        gsc_property_uri=prop.gsc_property_uri,
        rows_count=len(cached_rows),
        totals=totals,
        caveat=check_gsc_logging_caveat(start_dt, end_dt),
        quick_wins=detect_quick_wins(row_dicts),
        rows=[GscMetricRowResponse.model_validate(r) for r in cached_rows[:200]],
    )


@router.get("/gsc/analytics", response_model=GscAnalyticsSummaryResponse)
def gsc_get_cached_analytics(
    property_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    days: int = Query(default=28, ge=1, le=480),
) -> GscAnalyticsSummaryResponse:
    """Read cached GSC search analytics and position 4-10 quick wins."""
    prop = db.scalar(
        select(Property).where(Property.id == property_id, Property.user_id == current_user.id)
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found")

    end_dt = datetime.now(UTC).date()
    start_dt = end_dt - timedelta(days=days)
    rows = db.scalars(
        select(GscMetricDaily)
        .where(
            GscMetricDaily.property_id == prop.id,
            GscMetricDaily.metric_date >= start_dt,
            GscMetricDaily.metric_date <= end_dt,
        )
        .order_by(GscMetricDaily.impressions.desc())
    ).all()
    tot_clicks = sum(r.clicks for r in rows)
    tot_imps = sum(r.impressions for r in rows)
    totals = {
        "clicks": float(tot_clicks),
        "impressions": float(tot_imps),
        "ctr": round(tot_clicks / tot_imps, 4) if tot_imps else 0.0,
        "position": round(sum(r.position for r in rows) / len(rows), 2) if rows else 0.0,
    }
    row_dicts = [
        {
            "query_text": r.query_text,
            "page_url": r.page_url,
            "clicks": r.clicks,
            "impressions": r.impressions,
            "ctr": r.ctr,
            "position": r.position,
        }
        for r in rows
    ]
    return GscAnalyticsSummaryResponse(
        property_id=prop.id,
        gsc_property_uri=prop.gsc_property_uri,
        rows_count=len(rows),
        totals=totals,
        caveat=check_gsc_logging_caveat(start_dt, end_dt),
        quick_wins=detect_quick_wins(row_dicts),
        rows=[GscMetricRowResponse.model_validate(r) for r in rows[:200]],
    )


@router.post("/gsc/inspect")
async def gsc_inspect_url_endpoint(
    payload: GscInspectRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Inspect live Google index status for a URL."""
    prop, conn = _resolve_property_and_connection(db, current_user, payload.property_id, min_tier=1)
    if not prop.gsc_property_uri:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Property does not have a bound gsc_property_uri",
        )
    try:
        token = await get_valid_access_token(db, conn)
        return await inspect_gsc_url(token, prop.gsc_property_uri, payload.inspection_url)
    except (GoogleAuthError, GscApiError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/gsc/sitemaps")
async def gsc_list_sitemaps_endpoint(
    property_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List submitted sitemaps and error counts from GSC."""
    prop, conn = _resolve_property_and_connection(db, current_user, property_id, min_tier=1)
    if not prop.gsc_property_uri:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Property does not have a bound gsc_property_uri",
        )
    try:
        token = await get_valid_access_token(db, conn)
        return await list_gsc_sitemaps(token, prop.gsc_property_uri)
    except (GoogleAuthError, GscApiError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/ga4/properties")
async def ga4_list_properties(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    connection_id: uuid.UUID | None = None,
) -> list[dict[str, str]]:
    """List GA4 properties available on the connected Google account."""
    if connection_id:
        conn = _get_owned_connection(db, current_user, connection_id)
    else:
        conn_row = db.scalar(
            select(GoogleConnection)
            .where(
                GoogleConnection.user_id == current_user.id,
                GoogleConnection.credential_tier >= 2,
                GoogleConnection.status == "active",
            )
            .limit(1)
        )
        if conn_row is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Connect Google Analytics 4 first",
            )
        conn = conn_row
    try:
        token = await get_valid_access_token(db, conn)
        return await list_ga4_properties(token)
    except (GoogleAuthError, Ga4ApiError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


def _build_ga4_summary(
    prop: Property, rows: list[Ga4MetricDaily]
) -> Ga4AnalyticsSummaryResponse:
    channel_totals: dict[str, dict[str, int]] = {}
    for r in rows:
        bucket = channel_totals.setdefault(
            r.channel_group, {"sessions": 0, "users": 0, "conversions": 0}
        )
        bucket["sessions"] += r.sessions
        bucket["users"] += r.users
        bucket["conversions"] += r.conversions

    return Ga4AnalyticsSummaryResponse(
        property_id=prop.id,
        ga4_property_id=prop.ga4_property_id,
        rows_count=len(rows),
        channel_totals=channel_totals,
        caveat=GA4_AI_CHANNEL_CAVEAT,
        rows=[Ga4MetricRowResponse.model_validate(r) for r in rows[:200]],
    )


@router.post("/ga4/sync", response_model=Ga4AnalyticsSummaryResponse)
async def ga4_sync(
    payload: Ga4SyncRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Ga4AnalyticsSummaryResponse:
    """Sync GA4 Organic Search & AI Assistants telemetry into DB cache."""
    prop, conn = _resolve_property_and_connection(db, current_user, payload.property_id, min_tier=2)
    if not prop.ga4_property_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Property does not have a bound ga4_property_id",
        )
    end_dt = datetime.now(UTC).date()
    start_dt = end_dt - timedelta(days=payload.days)

    if payload.force_refresh or not is_ga4_cache_fresh(db, prop.id):
        try:
            token = await get_valid_access_token(db, conn)
            report = await run_ga4_report(
                token, prop.ga4_property_id, start_date=start_dt, end_date=end_dt
            )
        except (GoogleAuthError, Ga4ApiError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
            ) from exc
        persist_ga4_daily_rows(
            db, prop.id, report["rows"], start_date=start_dt, end_date=end_dt
        )

    rows = list(
        db.scalars(
            select(Ga4MetricDaily)
            .where(
                Ga4MetricDaily.property_id == prop.id,
                Ga4MetricDaily.metric_date >= start_dt,
                Ga4MetricDaily.metric_date <= end_dt,
            )
            .order_by(Ga4MetricDaily.sessions.desc())
        ).all()
    )
    return _build_ga4_summary(prop, rows)


@router.get("/ga4/analytics", response_model=Ga4AnalyticsSummaryResponse)
def ga4_get_cached_analytics(
    property_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    days: int = Query(default=28, ge=1, le=480),
) -> Ga4AnalyticsSummaryResponse:
    """Read cached GA4 Organic Search & AI Assistants telemetry."""
    prop = db.scalar(
        select(Property).where(Property.id == property_id, Property.user_id == current_user.id)
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found")

    end_dt = datetime.now(UTC).date()
    start_dt = end_dt - timedelta(days=days)
    rows = list(
        db.scalars(
            select(Ga4MetricDaily)
            .where(
                Ga4MetricDaily.property_id == prop.id,
                Ga4MetricDaily.metric_date >= start_dt,
                Ga4MetricDaily.metric_date <= end_dt,
            )
            .order_by(Ga4MetricDaily.sessions.desc())
        ).all()
    )
    return _build_ga4_summary(prop, rows)


@router.get("/ga4/correlation")
def ga4_gsc_audit_correlation(
    property_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    days: int = Query(default=28, ge=1, le=480),
) -> dict[str, Any]:
    """Return URL-level correlation joining GA4, GSC, and latest 4-pillar audit scores."""
    prop = db.scalar(
        select(Property).where(Property.id == property_id, Property.user_id == current_user.id)
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found")
    return {
        "property_id": str(prop.id),
        "days": days,
        "caveat": GA4_AI_CHANNEL_CAVEAT,
        "rows": build_landing_page_correlation(db, prop.id, days=days),
    }


def _resolve_google_api_key(db: Session, user: User) -> str | None:
    conn = db.scalar(
        select(GoogleConnection)
        .where(
            GoogleConnection.user_id == user.id,
            GoogleConnection.auth_mode == "api_key_only",
            GoogleConnection.status == "active",
        )
        .order_by(GoogleConnection.updated_at.desc())
        .limit(1)
    )
    if conn is not None:
        creds = decrypt_connection_credentials(conn)
        raw_key = creds.get("api_key")
        if isinstance(raw_key, str) and raw_key.strip():
            return raw_key.strip()
    env_key = get_settings().google_api_key.strip()
    return env_key or None


@router.get("/psi")
async def get_pagespeed_insights(
    url: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    strategy: str = Query(default="mobile"),
) -> dict[str, Any]:
    """Run PageSpeed Insights v5 (CWV LCP/INP/CLS + Lighthouse + AGENTIC_BROWSING X/N)."""
    api_key = _resolve_google_api_key(db, current_user)
    try:
        return await run_pagespeed_insights(url, strategy=strategy, api_key=api_key)
    except PsiApiError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/crux-history")
async def get_crux_history(
    origin: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    form_factor: str | None = Query(default=None),
) -> dict[str, Any]:
    """Fetch 25-week Chrome UX Report history (LCP, INP, CLS)."""
    api_key = _resolve_google_api_key(db, current_user)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configure a Google API key (Tier 0) to query CrUX 25-week history",
        )
    try:
        return await query_crux_history(
            api_key=api_key, origin=origin, form_factor=form_factor
        )
    except CruxApiError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
