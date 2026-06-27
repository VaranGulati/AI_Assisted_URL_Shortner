# [TRACE: ADDED] Created QR Code generator router for Phase 2 to produce PNG stream representations of short URLs.
"""
QR Code API endpoint.

GET /api/urls/{short_code}/qr — Generates a QR Code image redirecting to the short URL.
"""

import io

import qrcode
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import get_url_service
from app.config import get_settings
from app.services.url_service import URLService

router = APIRouter(prefix="/api", tags=["QR Codes"])


@router.get(
    "/urls/{short_code}/qr",
    summary="Generate QR Code",
    description="Returns a PNG stream representing the QR code of the shortened URL.",
)
async def generate_qr_code(
    short_code: str,
    url_service: URLService = Depends(get_url_service),
) -> StreamingResponse:
    """Generate QR Code for the short URL and stream the PNG image back to client."""
    settings = get_settings()

    # 1. Verify that short URL mapping exists (raises 404 if not found)
    # Get sequence lookup or alias lookup from repository
    url_record = await url_service.url_repo.get_by_short_code(short_code)
    if not url_record:
        # Let URLService standard exceptions handle it
        from app.core.exceptions import URLNotFoundError
        raise URLNotFoundError(short_code)

    # 2. Build the target short URL address
    target_url = f"{settings.BASE_URL}/{short_code}"

    # 3. Generate QR code image
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(target_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    # 4. Stream PNG payload
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    return StreamingResponse(buf, media_type="image/png")
