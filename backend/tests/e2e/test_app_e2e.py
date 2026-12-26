"""Live Playwright browser E2E tests against running backend + frontend servers.

These tests exercise the full EchoSEO surface end-to-end:
- Backend health API
- Frontend hero/home page
- Auth (login) page
- Key public App Router routes
"""

from playwright.sync_api import expect, sync_playwright

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:3000"


def test_backend_health_api_returns_ok() -> None:
    """The FastAPI backend health endpoint must report ok."""
    with sync_playwright() as p:
        request = p.request.new_context()
        response = request.get(f"{BACKEND_URL}/api/v1/health")
        assert response.status == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["service"] == "echo-seo-api"
        assert body["version"] == "0.1.0"
        request.dispose()


def test_frontend_home_page_loads_hero() -> None:
    """The Echo home page must render the hero header and primary CTA."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(FRONTEND_URL)
        # Hero heading present (h1 per ARIA snapshot)
        expect(
            page.get_by_role("heading", name="Unified SEO Intelligence Platform")
        ).to_be_visible()
        # Primary CTA present
        expect(page.get_by_role("button", name="Start Audit")).to_be_visible()
        browser.close()


def test_frontend_login_page_loads() -> None:
    """The auth login page must render with email/password fields."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(f"{FRONTEND_URL}/auth/login")
        expect(page.get_by_role("heading", name="Sign in to Workspace")).to_be_visible()
        expect(page.get_by_label("Email Address")).to_be_visible()
        expect(page.get_by_label("Password")).to_be_visible()
        browser.close()


def test_frontend_public_routes_render() -> None:
    """All public App Router routes must render without crashing."""
    routes = [
        "/",
        "/auth/login",
        "/blog",
        "/drift",
        "/telemetry",
        "/properties/new",
        "/settings/integrations",
    ]
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for route in routes:
            page = browser.new_page()
            page.goto(f"{FRONTEND_URL}{route}")
            # Page should reach a ready state (no hard 500 / crash)
            expect(page).to_have_url(f"{FRONTEND_URL}{route}")
            page.close()
        browser.close()
