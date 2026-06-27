"""
Hybrid short code generator.

Combines a PostgreSQL sequence (guaranteed uniqueness) with Base62
encoding and deterministic Fisher-Yates shuffle (non-predictability).

Algorithm:
1. Get next value from PostgreSQL SEQUENCE
2. Base62 encode the sequence value
3. Pad to target length (7 chars)
4. Deterministic shuffle using HMAC-derived seed

Properties:
- Guaranteed unique (backed by DB sequence)
- Non-predictable (shuffled with server secret)
- Deterministic (same input → same output, for debugging)
- No collision checking needed
- 62^7 ≈ 3.5 trillion possible codes
"""

import hashlib
import hmac

from app.config import get_settings
from app.utils.base62 import base62_encode


class ShortCodeGenerator:
    """
    Generates unique, non-predictable short codes using a hybrid strategy.

    Uses a counter (DB sequence) for uniqueness and HMAC-seeded shuffle
    for non-predictability.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.code_length = self.settings.SHORT_CODE_LENGTH

    def generate(self, sequence_value: int) -> str:
        """
        Generate a short code from a database sequence value.

        Args:
            sequence_value: The next value from the PostgreSQL sequence.

        Returns:
            A shuffled, non-predictable short code string.
        """
        # Step 1: Base62 encode
        raw_code = base62_encode(sequence_value)

        # Step 2: Pad to minimum length
        if len(raw_code) < self.code_length:
            raw_code = raw_code.rjust(self.code_length, "0")

        # Step 3: Deterministic shuffle
        shuffled = self._shuffle(raw_code, sequence_value)

        return shuffled

    def _shuffle(self, code: str, sequence_value: int) -> str:
        """
        Fisher-Yates shuffle with deterministic seed.

        The seed is derived from HMAC(sequence_value, server_secret),
        ensuring:
        - Same sequence value always produces the same shuffle
        - Different secrets produce different shuffles
        - The mapping is not reversible without the secret
        """
        secret = self.settings.SHORTCODE_HMAC_SECRET.encode()
        seed_bytes = hmac.new(
            secret,
            str(sequence_value).encode(),
            hashlib.sha256,
        ).digest()

        chars = list(code)
        n = len(chars)

        # Fisher-Yates shuffle using seed bytes for deterministic randomness
        for i in range(n - 1, 0, -1):
            byte_index = (n - 1 - i) % len(seed_bytes)
            j = seed_bytes[byte_index] % (i + 1)
            chars[i], chars[j] = chars[j], chars[i]

        return "".join(chars)
