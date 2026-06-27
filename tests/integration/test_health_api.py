from httpx import AsyncClient


class TestHealthAPI:
    """Integration tests for the Health check API endpoint (/health)."""

    async def test_health_check_success(self, client: AsyncClient) -> None:
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()

        # Verify schema structure
        assert "status" in data
        assert data["status"] in ["healthy", "degraded", "unhealthy"]
        assert "uptime_seconds" in data
        assert "version" in data
        assert "checks" in data
        assert "postgresql" in data["checks"]
        assert "redis" in data["checks"]

        # checks status should be "up" in clean test environment
        assert data["checks"]["postgresql"]["status"] == "up"
        assert data["checks"]["redis"]["status"] == "up"
        assert isinstance(data["checks"]["postgresql"]["latency_ms"], float)
        assert isinstance(data["checks"]["redis"]["latency_ms"], float)
