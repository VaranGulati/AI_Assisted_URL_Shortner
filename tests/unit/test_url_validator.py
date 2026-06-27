from app.services.url_validator import URLValidator


class TestURLValidator:
    """Unit tests for URLValidator covering safety rules, protocols, SSRF protection."""

    def test_valid_urls(self) -> None:
        validator = URLValidator()
        valid = [
            "https://www.google.com",
            "http://example.com/path?query=val#hash",
            "https://github.com/trending",
        ]
        for url in valid:
            is_ok, err = validator.validate(url)
            assert is_ok is True
            assert err is None

    def test_invalid_schemes(self) -> None:
        validator = URLValidator()
        invalid = [
            "ftp://files.example.com",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "mailto:test@example.com",
        ]
        for url in invalid:
            is_ok, err = validator.validate(url)
            assert is_ok is False
            assert "URL scheme must be" in err

    def test_ssrf_protection_localhost(self) -> None:
        validator = URLValidator()
        localhosts = [
            "http://localhost",
            "http://127.0.0.1",
            "https://0.0.0.0:8080",
            "http://[::1]",
        ]
        for url in localhosts:
            is_ok, err = validator.validate(url)
            assert is_ok is False
            assert "localhost" in err or "private IP" in err

    def test_ssrf_protection_private_ips(self) -> None:
        validator = URLValidator()
        private_ips = [
            "http://192.168.1.1",
            "https://10.0.0.1/admin",
            "http://172.16.0.100",
        ]
        for url in private_ips:
            is_ok, err = validator.validate(url)
            assert is_ok is False
            assert "private IP" in err

    def test_malicious_pattern_detection(self) -> None:
        validator = URLValidator()
        malicious = [
            "http://phishing-site.com",
            "http://get-your-malware.org/virus.exe",
            "http://safe-site.com/data:text/html",
        ]
        for url in malicious:
            is_ok, err = validator.validate(url)
            assert is_ok is False
            assert "malicious patterns" in err

    def test_length_limits(self) -> None:
        validator = URLValidator()
        long_url = "https://example.com/" + "a" * 2050
        is_ok, err = validator.validate(long_url)
        assert is_ok is False
        assert "exceed 2048 characters" in err
