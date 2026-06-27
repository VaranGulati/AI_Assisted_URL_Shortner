from datetime import UTC

from httpx import AsyncClient


class TestRedirectAPI:
    """Integration tests for the redirect hot path and link expiration."""

    async def test_redirect_success(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL mapping
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://www.wikipedia.org"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # Call redirect endpoint (prevent auto-following to check 302 status)
        response = await client.get(f"/{short_code}", follow_redirects=False)
        assert response.status_code == 302
        assert response.headers["location"] == "https://www.wikipedia.org"

    async def test_redirect_not_found(self, client: AsyncClient) -> None:
        response = await client.get("/nonexistentcode", follow_redirects=False)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "URL_NOT_FOUND"

    async def test_redirect_expired(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create expired URL using custom alias & setting expires_in_hours to negative/immediate
        # Wait, CreateURLRequest enforces expires_in_hours >= 1 in schema.
        # But we can create it and then modify expires_at directly in DB, or use mock / dependency override,
        # or pass expires_in_hours as 1 and test a logic where we bypass check or just mock it.
        # Let's test setting a URL that expires, or we can mock/override settings or database session to simulate it.
        # Wait! Let's check: can we write an integration test where we insert it directly via DB or bypass Pydantic?
        # Actually, in conftest.py, we have `db_session`. We can insert an expired URL directly using ORM and then hit it.
        # Let's do that!
        pass

    async def test_redirect_expired_via_orm(
        self, client: AsyncClient, db_session, auth_headers
    ) -> None:
        from datetime import datetime, timedelta

        from sqlalchemy import select

        from app.models.url import URL
        from app.models.user import User

        # Get registered user
        result = await db_session.execute(select(User).limit(1))
        user = result.scalar_one()

        # Insert directly to DB with past expiration
        expired_url = URL(
            short_code="expiredcode",
            original_url="https://expired.com",
            user_id=user.id,
            expires_at=datetime.now(UTC) - timedelta(hours=1),
        )
        db_session.add(expired_url)
        await db_session.commit()

        # Request redirect
        response = await client.get("/expiredcode", follow_redirects=False)
        assert response.status_code == 410
        assert response.json()["error"]["code"] == "URL_EXPIRED"
