"""
Redirect endpoint — the hot path.

GET /{short_code} — Resolves short code and redirects (302) to original URL.
Click counting is done asynchronously to minimize redirect latency.
"""

# [TRACE: EDITED] Imported Request from fastapi to retrieve client metadata (IP, UA, Referrer) on redirection.
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import RedirectResponse

from app.api.deps import get_redirect_service
from app.services.redirect_service import RedirectService

router = APIRouter(tags=["Redirect"])


@router.get(
    "/{short_code}",
    summary="Redirect to original URL",
    description="Resolves a short code and issues a 302 redirect to "
    "the original URL. Click count is incremented asynchronously.",
    response_class=RedirectResponse,
    status_code=302,
    responses={
        302: {"description": "Redirect to the original URL"},
        404: {"description": "Short code not found"},
        410: {"description": "Short URL has expired"},
    },
)
async def redirect_to_url(
    short_code: str,
    background_tasks: BackgroundTasks,
    request: Request,
    redirect_service: RedirectService = Depends(get_redirect_service),
) -> RedirectResponse:
    """
    Resolve short code → original URL and redirect.

    Uses 302 (temporary) redirect to ensure every click is trackable.
    Click counting happens in a background task to keep response fast.
    """
    original_url = await redirect_service.resolve(short_code)

    # [TRACE: ADDED] Extract client request headers and IP to pass to async MongoDB logger.
    client_ip = request.client.host if request.client else "127.0.0.1"
    user_agent = request.headers.get("user-agent")
    referrer = request.headers.get("referer")

    # Increment click count and log analytics in background (fire-and-forget)
    background_tasks.add_task(
        redirect_service.record_click,
        short_code,
        client_ip,
        user_agent,
        referrer,
    )

    return RedirectResponse(url=original_url, status_code=302)
