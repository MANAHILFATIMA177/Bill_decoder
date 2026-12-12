import io

from PIL import Image, ImageOps

MAX_SIDE = 2200
MAX_PIXELS = 40_000_000  # ~40 MP: far above any phone photo of a bill, far below a decompression bomb


def prepare_image(data: bytes) -> tuple[bytes, str]:
    """Decode bytes, fix EXIF rotation, downscale, return (jpeg_bytes, mime).

    Raises ValueError if the bytes are not a readable image.
    """
    try:
        raw = Image.open(io.BytesIO(data))
        if raw.width * raw.height > MAX_PIXELS:  # header is read lazily, so this is checked before decoding
            raise ValueError(f"image is too large ({raw.width}x{raw.height})")
        img = ImageOps.exif_transpose(raw).convert("RGB")
    except Exception as e:
        raise ValueError(f"not a readable image: {e}") from e
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue(), "image/jpeg"


def load_image(path: str) -> tuple[bytes, str]:
    """Load an image file from disk (see prepare_image)."""
    with open(path, "rb") as f:
        return prepare_image(f.read())
