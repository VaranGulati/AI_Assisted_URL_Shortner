# [TRACE: ADDED] Created integration tests for Phase 2 MongoDB click tracking and analytics queries.
"""Integration tests for analytics APIs."""

from httpx import AsyncClient


class TestAnalyticsAPI:
    """Tests the redirection click logging and Mongo aggregation analytics endpoint."""

    async def test_redirect_logs_click_to_mongodb(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # 1. Create short URL mapping
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # 2. Trigger redirect (simulate redirect tracking with custom request headers)
        headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
            "Referer": "https://t.co/",
        }
        # Simulate click
        resp = await client.get(f"/{short_code}", headers=headers, follow_redirects=False)
        assert resp.status_code == 302

        # 3. Access analytics (should return the registered click logged in MongoDB)
        analytics_resp = await client.get(
            f"/api/urls/{short_code}/analytics",
            headers=auth_headers,
        )
        assert analytics_resp.status_code == 200
        data = analytics_resp.json()

        # Verify click details compiled correctly
        assert data["total_clicks"] == 1
        assert "Mobile" in data["devices"]
        assert data["devices"]["Mobile"] == 1
        assert "Safari" in data["browsers"]
        assert "https://t.co/" in data["referrers"]

    async def test_analytics_unauthorized_owner(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL with user 1
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # Register and login user 2
        user2_payload = {
            "email": "user2@example.com",
            "password": "StrongPassword123!",
        }
        await client.post("/api/auth/register", json=user2_payload)
        login_resp = await client.post("/api/auth/login", json=user2_payload)
        token2 = login_resp.json()["access_token"]
        auth_headers_2 = {"Authorization": f"Bearer {token2}"}

        # Attempt to access user 1's URL analytics as user 2 (should fail with 403 Forbidden)
        response = await client.get(
            f"/api/urls/{short_code}/analytics",
            headers=auth_headers_2,
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"

    async def test_analytics_caching(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://caching.com"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # First request (Cache Miss)
        resp1 = await client.get(f"/api/urls/{short_code}/analytics", headers=auth_headers)
        assert resp1.status_code == 200

        # Trigger a click log (increment counter)
        await client.get(f"/{short_code}", follow_redirects=False)

        # Second request (Cache Hit - should return cached value of 0 clicks instead of the new click count)
        resp2 = await client.get(f"/api/urls/{short_code}/analytics", headers=auth_headers)
        assert resp2.status_code == 200
        # Total clicks should still read 0 due to the 5-minute cache TTL
        assert resp2.json()["total_clicks"] == 0
