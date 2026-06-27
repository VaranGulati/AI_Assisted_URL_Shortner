# [TRACE: ADDED] Created integration tests for Phase 2 QR Code generator endpoint.
"""Integration tests for QR Code API."""

from httpx import AsyncClient


class TestQRAPI:
    """Verifies QR code creation and output stream format validation."""

    async def test_generate_qr_success(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        # Create URL
        create_resp = await client.post(
            "/api/shorten",
            json={"url": "https://www.google.com"},
            headers=auth_headers,
        )
        short_code = create_resp.json()["short_code"]

        # Request QR Code stream
        response = await client.get(f"/api/urls/{short_code}/qr")
        assert response.status_code == 200
        # Verify content type is image/png
        assert response.headers["content-type"] == "image/png"
        assert len(response.content) > 0  # Image payload is populated

    async def test_generate_qr_not_found(self, client: AsyncClient) -> None:
        response = await client.get("/api/urls/missingcode/qr")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "URL_NOT_FOUND"
