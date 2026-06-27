# [TRACE: ADDED] Created integration tests for Phase 2 Link Groups collection CRUD operations.
"""Integration tests for Link Groups API."""

from httpx import AsyncClient


class TestGroupAPI:
    """Verifies Group creation, URL assignment, listing, and validation checks."""

    async def test_create_and_list_groups(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create group
        create_resp = await client.post(
            "/api/groups",
            json={"name": "Marketing Links"},
            headers=auth_headers,
        )
        assert create_resp.status_code == 201
        assert create_resp.json()["name"] == "Marketing Links"

        # List groups
        list_resp = await client.get("/api/groups", headers=auth_headers)
        assert list_resp.status_code == 200
        groups = list_resp.json()
        assert len(groups) >= 1
        assert any(g["name"] == "Marketing Links" for g in groups)

    async def test_assign_url_to_group_and_list(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # 1. Create a URL
        url_resp = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
            headers=auth_headers,
        )
        short_code = url_resp.json()["short_code"]

        # 2. Create a Group
        group_resp = await client.post(
            "/api/groups",
            json={"name": "Search Collection"},
            headers=auth_headers,
        )
        group_id = group_resp.json()["id"]

        # 3. Associate URL to Group
        assign_resp = await client.post(
            f"/api/urls/{short_code}/group",
            json={"group_id": group_id},
            headers=auth_headers,
        )
        assert assign_resp.status_code == 204

        # 4. Query URLs in Group (page 1)
        urls_resp = await client.get(
            f"/api/groups/{group_id}/urls?page=1&page_size=10",
            headers=auth_headers,
        )
        assert urls_resp.status_code == 200
        data = urls_resp.json()
        assert data["total"] == 1
        assert data["items"][0]["short_code"] == short_code

    async def test_assign_url_to_group_unauthorized(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL with user 1
        url_resp = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
            headers=auth_headers,
        )
        short_code = url_resp.json()["short_code"]

        # Create Group with user 1
        group_resp = await client.post(
            "/api/groups",
            json={"name": "User 1 Group"},
            headers=auth_headers,
        )
        group_id = group_resp.json()["id"]

        # Register and login user 2
        user2_payload = {
            "email": "user2group@example.com",
            "password": "StrongPassword123!",
        }
        await client.post("/api/auth/register", json=user2_payload)
        login_resp = await client.post("/api/auth/login", json=user2_payload)
        token2 = login_resp.json()["access_token"]
        auth_headers_2 = {"Authorization": f"Bearer {token2}"}

        # Attempt to link user 1's URL to user 2's session (should raise 403 Forbidden)
        response = await client.post(
            f"/api/urls/{short_code}/group",
            json={"group_id": group_id},
            headers=auth_headers_2,
        )
        assert response.status_code == 403
