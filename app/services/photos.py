"""Profile photos, handled safely (TRUST_AND_SAFETY.md §3.1).

Every upload is opened and re-drawn by Pillow into a fresh WebP image:
- hidden data (EXIF, including GPS location) is not copied over,
- a file pretending to be an image fails to open,
- it is shrunk to at most 800 × 800 pixels.

Files get random names and live outside static/. Locally they are saved in
instance/uploads/. Cloudflare R2 replaces this folder once the operator's
account exists (PLAN.md §4); only this file changes then.
"""

import io
import secrets
import warnings
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 800
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
# Refuse absurd sizes before decoding (a small file can claim to be enormous).
MAX_PIXELS = 40_000_000


class PhotoError(ValueError):
    """The upload can't be used. The message says how to fix it."""


def _folder() -> Path:
    folder = Path(
        current_app.config.get("UPLOAD_FOLDER") or Path(current_app.instance_path) / "uploads"
    )
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def process_photo(data: bytes) -> bytes:
    """Return a clean, resized WebP version of an uploaded image."""
    if len(data) > MAX_BYTES:
        raise PhotoError("That photo is over 5 MB. Choose a smaller one.")
    if not data:
        raise PhotoError("Choose a photo to upload.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in ALLOWED_FORMATS:
                    raise PhotoError("Use a JPEG, PNG, WebP, or GIF photo.")
                width, height = image.size
                if width * height > MAX_PIXELS:
                    raise PhotoError("That image is too large. Choose a smaller one.")
                image.seek(0)
                image = ImageOps.exif_transpose(image)
                image = image.convert("RGB")
                image.thumbnail((MAX_SIDE, MAX_SIDE))
                out = io.BytesIO()
                # A new image with no metadata copied: no EXIF, no GPS.
                image.save(out, format="WEBP", quality=82, method=4)
                return out.getvalue()
    except PhotoError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Warning) as error:
        raise PhotoError("That file isn't a photo we can use. Try a JPEG or PNG.") from error


def save_photo(data: bytes) -> str:
    """Process and store a photo. Returns its storage key (a random file name)."""
    clean = process_photo(data)
    key = f"{secrets.token_urlsafe(24)}.webp"
    (_folder() / key).write_bytes(clean)
    return key


def delete_photo(key: str | None) -> None:
    if not key or not is_valid_key(key):
        return
    path = _folder() / key
    if path.exists():
        path.unlink()


def photo_path(key: str) -> Path | None:
    if not is_valid_key(key):
        return None
    path = _folder() / key
    return path if path.exists() else None


def is_valid_key(key: str) -> bool:
    """Keys are made by save_photo(). Anything else (like ../secret) is refused."""
    stem, _, extension = key.partition(".")
    return (
        extension == "webp"
        and 20 <= len(stem) <= 40
        and all(c.isalnum() or c in "-_" for c in stem)
    )
