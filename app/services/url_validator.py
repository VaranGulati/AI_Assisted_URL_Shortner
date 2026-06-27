"""
URL validation service.

Validates URLs for format, scheme, safety (SSRF prevention),
and basic malicious URL pattern detection.
"""

import ipaddress
import logging
import re
from urllib.parse import urlparse

from app.config import get_settings

logger = logging.getLogger(__name__)

# Basic patterns for known malicious URL indicators
MALICIOUS_PATTERNS = [
    r"(?i)phishing",
    r"(?i)malware",
    r"(?i)\.exe\s*$",
    r"(?i)data:text/html",
]


class URLValidator:
    """
    Validates URLs for safety and correctness.

    Checks performed:
    1. URL structure (parseable)
    2. Scheme validation (http/https only)
    3. Hostname presence
    4. Private/internal IP blocking (SSRF prevention)
    5. Malicious URL pattern detection
    6. Length limits
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    def validate(self, url: str) -> tuple[bool, str | None]:
        """
        Validate a URL for safety and correctness.

        Args:
            url: The URL string to validate.

        Returns:
            Tuple of (is_valid, error_message).
            error_message is None when is_valid is True.
        """
        # 1. Parse URL structure
        try:
            parsed = urlparse(url)
        except Exception:
            return False, "Unable to parse URL"

        # 2. Check scheme
        if parsed.scheme not in self.settings.ALLOWED_SCHEMES:
            return False, (
                f"URL scheme must be one of: "
                f"{', '.join(self.settings.ALLOWED_SCHEMES)}"
            )

        # 3. Check hostname exists
        if not parsed.hostname:
            return False, "URL must have a valid hostname"

        # 4. Block private/internal IPs (SSRF prevention)
        hostname = parsed.hostname.lower()
        blocked_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
        if hostname in blocked_hosts:
            return False, "URLs pointing to localhost are not allowed"

        # 5. Check for private IP ranges
        if self._is_private_ip(hostname):
            return False, "URLs pointing to private IP ranges are not allowed"

        # 6. Basic malicious URL detection
        for pattern in MALICIOUS_PATTERNS:
            if re.search(pattern, url):
                return False, "URL matches known malicious patterns"

        # 7. Length check
        if len(url) > 2048:
            return False, "URL must not exceed 2048 characters"

        return True, None

    @staticmethod
    def _is_private_ip(hostname: str) -> bool:
        """
        Check if a hostname resolves to a private IP address.

        This prevents SSRF attacks where a user submits a URL pointing
        to internal infrastructure.
        """
        try:
            ip = ipaddress.ip_address(hostname)
            return ip.is_private or ip.is_reserved or ip.is_loopback
        except ValueError:
            # Not an IP address (it's a hostname) — allow it
            return False
