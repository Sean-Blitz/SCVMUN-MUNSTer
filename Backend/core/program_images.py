"""Storage for the Event Program's uploaded images.

The image *rows* live in Postgres (`program_images`) and the bytes live on the server's
filesystem, following the same split as position papers. Two environment variables tune it:

    PROGRAM_IMAGE_DIR      storage root. Defaults to Backend/crud/program_images for
                           development; on the server point it somewhere under /data such
                           as /data/program-images so a redeploy cannot wipe the files.
    PROGRAM_IMAGE_MAX_MB   largest accepted image, in MB (default 5).

The content type is sniffed from the file's own bytes rather than trusted from the
multipart header. SVG is deliberately not accepted: it can contain script and is served
from the API's own origin.
"""

import os
import secrets
from pathlib import Path

DEFAULT_PROGRAM_IMAGE_DIR = (
    Path(__file__).resolve().parents[1] / "crud" / "program_images"
)

MAX_PROGRAM_IMAGE_BYTES = int(os.getenv("PROGRAM_IMAGE_MAX_MB", "5")) * 1024 * 1024

# The accepted image types, keyed by the MIME type returned to the browser. The value is
# the extension used for the generated storage name.
IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def image_dir() -> Path:
    """The configured storage root. Reads use this; writes call ensure_image_dir."""
    return Path(os.getenv("PROGRAM_IMAGE_DIR") or DEFAULT_PROGRAM_IMAGE_DIR)


def ensure_image_dir() -> Path:
    """The storage root, created if it is not there yet."""
    root = image_dir()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sniff_image_type(data: bytes) -> str | None:
    """Return the MIME type the bytes actually are, or None when this is not an image.

    Checking the magic bytes matters: a browser-supplied Content-Type is just another
    request field, so it cannot be what decides whether a file is served back as an image.
    """
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


def new_image_name(content_type: str) -> str:
    """A fresh, unguessable file name with the extension for the sniffed type."""
    extension = IMAGE_TYPES[content_type]
    return f"program-{secrets.token_hex(16)}{extension}"


def image_path(relative_name: str) -> Path:
    """Absolute path for a stored image, refusing anything outside the storage root."""
    root = image_dir().resolve()
    path = (root / relative_name).resolve()
    if root not in path.parents:
        raise ValueError(f"Refusing a path outside the image directory: {relative_name!r}")
    return path


def save_image(relative_name: str, data: bytes) -> None:
    """Write an image atomically, the same way position papers are written."""
    ensure_image_dir()
    target = image_path(relative_name)
    part = target.with_suffix(target.suffix + ".part")
    try:
        descriptor = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(part, target)
    except OSError:
        part.unlink(missing_ok=True)
        raise


def delete_image(relative_name: str) -> bool:
    """Remove a stored image. Missing is success; an unremovable file reports False."""
    try:
        image_path(relative_name).unlink(missing_ok=True)
        return True
    except (OSError, ValueError):
        return False
