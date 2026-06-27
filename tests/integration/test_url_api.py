from httpx import AsyncClient


class TestURLAPI:
    """Integration tests for URL creation, listing, deleting, and aliases."""

    async def test_create_short_url_success(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["original_url"] == "https://www.google.com"
        assert "short_code" in data
        assert "short_url" in data
        assert data["is_custom_alias"] is False

    async def test_create_short_url_unauthorized(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
        )
        assert response.status_code == 401

    async def test_create_short_url_invalid(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/shorten",
            json={"url": "ftp://invalid-scheme.com"},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "INVALID_URL"

    async def test_create_short_url_idempotent(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        payload = {"url": "https://news.ycombinator.com"}
        # Create first time
        resp1 = await client.post("/api/shorten", json=payload, headers=auth_headers)
        assert resp1.status_code == 201
        code1 = resp1.json()["short_code"]

        # Create second time (should return existing mapping)
        resp2 = await client.post("/api/shorten", json=payload, headers=auth_headers)
        assert resp2.status_code == 201
        code2 = resp2.json()["short_code"]
        assert code1 == code2

    async def test_create_custom_alias(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        response = await client.post(
            "/api/shorten",
            json={"url": "https://github.com", "custom_alias": "my-github"},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["short_code"] == "my-github"
        assert data["is_custom_alias"] is True

    async def test_create_custom_alias_taken(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        payload = {"url": "https://github.com", "custom_alias": "my-alias"}
        # First creation
        await client.post("/api/shorten", json=payload, headers=auth_headers)
        # Second creation with same alias should fail
        response = await client.post(
            "/api/shorten",
            json={"url": "https://gitlab.com", "custom_alias": "my-alias"},
            headers=auth_headers,
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "ALIAS_TAKEN"

    async def test_get_url_info(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://python.org"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # Get Info
        info_resp = await client.get(
            f"/api/urls/{short_code}",
            headers=auth_headers,
        )
        assert info_resp.status_code == 200
        assert info_resp.json()["original_url"] == "https://python.org"

    async def test_list_urls_paginated(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create multiple URLs
        urls = ["https://url1.com", "https://url2.com", "https://url3.com"]
        for url in urls:
            await client.post(
                "/api/shorten",
                json={"url": url},
                headers=auth_headers,
            )

        # List URLs page 1 with page_size 2
        response = await client.get(
            "/api/urls?page=1&page_size=2",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2
        assert data["total"] >= 3
        assert data["page"] == 1
        assert data["page_size"] == 2
        assert data["total_pages"] >= 2

    async def test_delete_url_success(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://to-delete.com"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # Delete URL
        delete_resp = await client.delete(
            f"/api/urls/{short_code}",
            headers=auth_headers,
        )
        assert delete_resp.status_code == 204

        # Retrieve deleted URL info should fail
        info_resp = await client.get(
            f"/api/urls/{short_code}",
            headers=auth_headers,
        )
        assert info_resp.status_code == 404
