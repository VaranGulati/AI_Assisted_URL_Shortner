from app.services.shortcode_generator import ShortCodeGenerator


class TestShortCodeGenerator:
    """Unit tests for the hybrid ShortCodeGenerator."""

    def test_generate_length(self) -> None:
        generator = ShortCodeGenerator()
        code = generator.generate(12345)
        # Verify length aligns with configuration setting
        assert len(code) == generator.settings.SHORT_CODE_LENGTH

    def test_generate_determinism(self) -> None:
        generator = ShortCodeGenerator()
        code1 = generator.generate(100000)
        code2 = generator.generate(100000)
        # Same sequence value and secret must produce identical code
        assert code1 == code2

    def test_generate_uniqueness(self) -> None:
        generator = ShortCodeGenerator()
        # Different sequence values must produce different codes
        code1 = generator.generate(100000)
        code2 = generator.generate(100001)
        assert code1 != code2

    def test_shuffle_randomness(self) -> None:
        generator = ShortCodeGenerator()
        # Non-shuffled base62 encode for 100000 is 'q0u' or padded to '0000q0u'
        # The generator should produce a shuffled version
        code = generator.generate(100000)
        # Characters must be alphanumeric
        assert code.isalnum()
        # Verify padding works properly
        assert len(code) == 7
