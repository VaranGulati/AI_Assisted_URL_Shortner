from httpx import AsyncClient


class TestAuthAPI:
    """Integration tests for Auth API endpoints (/api/auth/*)."""

    async def test_register_success(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "newuser@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@example.com"
        assert "id" in data
        assert data["is_active"] is True

    async def test_register_duplicate_email(self, client: AsyncClient) -> None:
        user_payload = {
            "email": "dup@example.com",
            "password": "StrongPassword123!",
        }
        # First registration
        await client.post("/api/auth/register", json=user_payload)
        # Second registration should fail
        response = await client.post("/api/auth/register", json=user_payload)
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "EMAIL_TAKEN"

    async def test_register_invalid_password(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "weakpass@example.com",
                "password": "weak",
            },
        )
        # Should fail schema validation (HTTP 422)
        assert response.status_code == 422

    async def test_login_success(self, client: AsyncClient) -> None:
        # Register user
        user_data = {
            "email": "loginuser@example.com",
            "password": "StrongPassword123!",
        }
        await client.post("/api/auth/register", json=user_data)

        # Login
        response = await client.post("/api/auth/login", json=user_data)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert isinstance(data["expires_in"], int)

    async def test_login_invalid_credentials(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "WrongPassword123!",
            },
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"

    async def test_refresh_token_rotation(self, client: AsyncClient) -> None:
        # Register & Login
        user_data = {
            "email": "refreshuser@example.com",
            "password": "StrongPassword123!",
        }
        await client.post("/api/auth/register", json=user_data)
        login_resp = await client.post("/api/auth/login", json=user_data)
        old_refresh = login_resp.json()["refresh_token"]

        # Exchange refresh token
        refresh_resp = await client.post(
            "/api/auth/refresh", json={"refresh_token": old_refresh}
        )
        assert refresh_resp.status_code == 200
        new_data = refresh_resp.json()
        assert "access_token" in new_data
        assert "refresh_token" in new_data
        assert new_data["refresh_token"] != old_refresh  # Verify rotation happened

        # Reusing the old refresh token must fail (revoked on use)
        reuse_resp = await client.post(
            "/api/auth/refresh", json={"refresh_token": old_refresh}
        )
        assert reuse_resp.status_code == 401
