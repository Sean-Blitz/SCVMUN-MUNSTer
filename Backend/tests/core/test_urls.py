"""Unit tests for the shared link validator."""

import pytest

from core.domain import urls
from core.domain.errors import InvalidUrl


def test_http_and_https_urls_are_trimmed_and_kept():
    assert urls.validate_http_url("  https://example.test/a  ") == "https://example.test/a"
    assert urls.validate_http_url("http://example.test") == "http://example.test"


def test_a_blank_url_is_none():
    assert urls.validate_http_url(None) is None
    assert urls.validate_http_url("   ") is None


@pytest.mark.parametrize(
    "value",
    [
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "/relative/path",
        "example.test",
        "//evil.test/path",
        "ftp://example.test/file",
        "https://example.test/with space",
    ],
)
def test_anything_else_is_refused(value):
    with pytest.raises(InvalidUrl):
        urls.validate_http_url(value)
