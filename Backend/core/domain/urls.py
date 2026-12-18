"""Validation for links that are rendered into an ``href`` attribute.

Conference links and school invoice URLs are the only database values that reach the SPA
as a URL rather than as text. A scheme such as ``javascript:`` or ``data:`` would turn a
stored link into script execution with the page's full privileges, so only absolute
http(s) URLs are accepted. The same rule is repeated in ``Frontend/src/utils/url.js`` as
defense in depth.
"""

from urllib.parse import urlsplit

from core.domain.errors import InvalidUrl


def validate_http_url(value: str | None) -> str | None:
    """Trim ``value`` and require an absolute http(s) URL.

    A blank value is ``None`` - the caller decides whether the field was required. Anything
    else that is not an absolute http(s) URL raises :class:`InvalidUrl`, so a bad link is
    distinguishable from an omitted one.
    """
    if value is None:
        return None

    url = value.strip()
    if not url:
        return None

    # Whitespace and control characters can hide a scheme from naive parsers and are never
    # valid in the links this project stores.
    if any(
        character.isspace() or ord(character) < 0x20 or ord(character) == 0x7F
        for character in url
    ):
        raise InvalidUrl()

    try:
        parsed = urlsplit(url)
    except ValueError:
        raise InvalidUrl() from None

    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise InvalidUrl()

    return url


def validate_link_url(value: str | None) -> str | None:
    """Trim ``value`` and accept an absolute http(s) URL or a same-site path.

    Login-screen buttons can point at another conference site ("https://...") or at a
    page inside this SPA ("/program"). A protocol-relative "//host" is an external URL in
    disguise, and a backslash can be read as a slash by browsers, so both are refused.
    """
    if value is None:
        return None

    url = value.strip()
    if not url:
        return None

    if any(
        character.isspace() or ord(character) < 0x20 or ord(character) == 0x7F
        for character in url
    ):
        raise InvalidUrl()

    if "\\" in url:
        raise InvalidUrl()

    if url.startswith("/"):
        if url.startswith("//"):
            raise InvalidUrl()
        return url

    return validate_http_url(url)
