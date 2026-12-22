"""File storage for full-screen announcement images.

The image rows live in Postgres (`announcement_images`) and the bytes live under
ANNOUNCEMENT_IMAGE_DIR, like Event Program images. JPEG, PNG and WebP are accepted; SVG
(script) and GIF (animation) are deliberately refused. Images are never served directly by
nginx; the API checks the account's role before streaming a file.
"""

import os
import secrets
from pathlib import Path

DEFAULT_ANNOUNCEMENT_IMAGE_DIR = Path(__file__).resolve().parents[1] / "crud" / "announcement_images"
MAX_ANNOUNCEMENT_IMAGE_BYTES = int(os.getenv("ANNOUNCEMENT_IMAGE_MAX_MB", "5")) * 1024 * 1024

IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def image_dir() -> Path:
    return Path(os.getenv("ANNOUNCEMENT_IMAGE_DIR") or DEFAULT_ANNOUNCEMENT_IMAGE_DIR)


def ensure_image_dir() -> Path:
    root = image_dir()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sniff_image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def new_image_name(content_type: str) -> str:
    return f"announcement-{secrets.token_hex(16)}{IMAGE_TYPES[content_type]}"


def image_path(relative_name: str) -> Path:
    root = image_dir().resolve()
    path = (root / relative_name).resolve()
    if root not in path.parents:
        raise ValueError(f"Refusing a path outside the image directory: {relative_name!r}")
    return path


def save_image(relative_name: str, data: bytes) -> None:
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
    try:
        image_path(relative_name).unlink(missing_ok=True)
        return True
    except (OSError, ValueError):
        return False
