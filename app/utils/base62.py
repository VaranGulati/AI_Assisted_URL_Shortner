"""
Base62 encoding and decoding utilities.

Used by the ShortCodeGenerator to convert sequence numbers into
compact, URL-safe alphanumeric strings.

Charset: 0-9 (10) + a-z (26) + A-Z (26) = 62 characters
Capacity: 62^7 ≈ 3.5 trillion possible codes
"""

CHARSET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = len(CHARSET)  # 62


def base62_encode(number: int) -> str:
    """
    Encode a non-negative integer to a Base62 string.

    Args:
        number: Non-negative integer to encode.

    Returns:
        Base62-encoded string.

    Raises:
        ValueError: If number is negative.

    Examples:
        >>> base62_encode(0)
        '0'
        >>> base62_encode(61)
        'Z'
        >>> base62_encode(62)
        '10'
    """
    if number < 0:
        raise ValueError("Cannot encode negative numbers")
    if number == 0:
        return CHARSET[0]

    chars: list[str] = []
    while number > 0:
        chars.append(CHARSET[number % BASE])
        number //= BASE

    return "".join(reversed(chars))


def base62_decode(encoded: str) -> int:
    """
    Decode a Base62 string back to an integer.

    Args:
        encoded: Base62-encoded string.

    Returns:
        Decoded integer value.

    Raises:
        ValueError: If string contains invalid characters.

    Examples:
        >>> base62_decode('0')
        0
        >>> base62_decode('Z')
        61
        >>> base62_decode('10')
        62
    """
    number = 0
    for char in encoded:
        index = CHARSET.index(char)
        number = number * BASE + index
    return number
