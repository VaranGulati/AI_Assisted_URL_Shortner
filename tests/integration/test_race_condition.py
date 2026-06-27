# [TRACE: ADDED] Created race condition recovery path tests (both sequential checks and manually simulated database IntegrityError rescue paths).
"""Integration tests for duplicate creation race conditions."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError

from app.models.url import URL
from app.services.url_service import URLService


class TestRaceCondition:
    """Verifies that duplicate creations of the same URL are resolved idempotently."""

    async def test_sequential_url_shortening_resolves_idempotently(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """Verify standard idempotent path returns same short URL without database crashes."""
        payload = {"url": "https://www.raceconditiontesting.com"}

        # Run them sequentially to verify the check-stage duplicate detection
        resp1 = await client.post("/api/shorten", json=payload, headers=auth_headers)
        resp2 = await client.post("/api/shorten", json=payload, headers=auth_headers)
        resp3 = await client.post("/api/shorten", json=payload, headers=auth_headers)

        # Verify that all responses succeeded with HTTP 201
        assert resp1.status_code == 201
        assert resp2.status_code == 201
        assert resp3.status_code == 201

        # Verify that all responses returned the EXACT SAME short_code
        assert resp1.json()["short_code"] == resp2.json()["short_code"]
        assert resp2.json()["short_code"] == resp3.json()["short_code"]

    async def test_race_condition_integrity_error_recovery(
        self, client: AsyncClient, auth_headers: dict[str, str]
    ) -> None:
        """
        Manually simulate a database unique constraint violation (IntegrityError).
        Verifies that URLService catches the IntegrityError, rolls back the savepoint,
        queries the database to find the concurrently inserted record, and returns it.
        """
        # Create a URL first to ensure it exists in the database
        payload = {"url": "https://www.integrityerrorrescue.com"}
        resp = await client.post("/api/shorten", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        existing_short_code = resp.json()["short_code"]

        # Mock repository layers
        mock_repo = AsyncMock()
        # 1st call to create raises IntegrityError (simulating concurrent insert race)
        mock_repo.create.side_effect = IntegrityError(
            statement="INSERT INTO urls ...",
            params=(),
            orig=Exception("Mock duplicate key value violates unique constraint")
        )

        # Instantiate a mock URL model with valid datetimes to satisfy Pydantic serialization
        now = datetime.now(UTC)
        mock_url_orm = URL(
            id=uuid.uuid4(),
            short_code=existing_short_code,
            original_url=payload["url"],
            user_id=uuid.uuid4(),
            is_custom_alias=False,
            is_active=True,
            click_count=0,
            created_at=now,
            updated_at=now
        )

        # [TRACE: EDITED] Configure check stage to return None (miss), then recovery query to return the duplicate URL.
        mock_repo.get_by_original_url_and_user.side_effect = [None, mock_url_orm]

        # Mock other dependencies
        mock_generator = MagicMock()
        mock_validator = MagicMock()
        mock_validator.validate.return_value = (True, "")
        mock_cache = AsyncMock()
        mock_db_session = AsyncMock()

        service = URLService(
            url_repo=mock_repo,
            shortcode_gen=mock_generator,
            url_validator=mock_validator,
            cache=mock_cache,
            db=mock_db_session
        )

        # Execute create URL which will trigger IntegrityError on insert
        response = await service.create_short_url(
            original_url=payload["url"],
            user_id=uuid.uuid4()
        )

        # Verify that URLService successfully caught the exception, rolled back the session,
        # queried the duplicate, and returned the duplicate response correctly!
        assert response.short_code == existing_short_code
        mock_db_session.rollback.assert_awaited_once()
        assert mock_repo.get_by_original_url_and_user.await_count == 2
