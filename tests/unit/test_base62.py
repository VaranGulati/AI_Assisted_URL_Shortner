import pytest

from app.utils.base62 import base62_decode, base62_encode


class TestBase62:
    """Unit tests for Base62 encoding and decoding."""

    def test_encode_zero(self) -> None:
        assert base62_encode(0) == "0"

    def test_encode_small_numbers(self) -> None:
        assert base62_encode(1) == "1"
        assert base62_encode(61) == "Z"
        assert base62_encode(62) == "10"

    def test_encode_large_number(self) -> None:
        encoded = base62_encode(999999999)
        assert isinstance(encoded, str)
        assert len(encoded) > 0
        # Check all characters belong to the Base62 charset
        charset = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        assert all(c in charset for c in encoded)

    def test_encode_negative_number_raises(self) -> None:
        with pytest.raises(ValueError, match="Cannot encode negative numbers"):
            base62_encode(-10)

    def test_decode_basic(self) -> None:
        assert base62_decode("0") == 0
        assert base62_decode("1") == 1
        assert base62_decode("Z") == 61
        assert base62_decode("10") == 62

    def test_roundtrip(self) -> None:
        test_values = [0, 1, 62, 12345, 999999, 1000000000]
        for val in test_values:
            assert base62_decode(base62_encode(val)) == val

    def test_decode_invalid_chars_raises(self) -> None:
        with pytest.raises(ValueError):
            # Non-alphanumeric character
            base62_decode("abc_12")
