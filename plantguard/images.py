from io import BytesIO
import warnings
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
ALLOWED = {"JPEG", "PNG", "WEBP"}
class ImageValidationError(ValueError):
    pass

def validate_image(stream):
    data = stream.read(MAX_BYTES + 1)
    if not data:
        raise ImageValidationError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise ImageValidationError("Image is too large. Choose a file up to 8 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as original:
                fmt = original.format
                if fmt not in ALLOWED:
                    raise ImageValidationError("Only JPEG, PNG and WEBP images are supported.")
                if original.width * original.height > MAX_PIXELS:
                    raise ImageValidationError("Image exceeds the 20 megapixel limit.")
                if getattr(original, "n_frames", 1) != 1:
                    raise ImageValidationError("Choose a still image, not an animation.")
                original.verify()
            with Image.open(BytesIO(data)) as original:
                corrected = ImageOps.exif_transpose(original)
                width, height = corrected.size
                if min(width, height) < 128:
                    raise ImageValidationError("Image must be at least 128 × 128 pixels.")
                corrected.thumbnail((1536, 1536), Image.Resampling.LANCZOS)
                image = corrected.convert("RGB")
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ImageValidationError("The file is not a readable, supported image.")
    sample = image.copy()
    sample.thumbnail((384, 384))
    gray = np.asarray(sample.convert("L"), dtype=np.float32)
    brightness = float(gray.mean())
    # A lightweight focus heuristic. It is not leaf or disease detection.
    laplacian = -4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:]
    sharpness = float(laplacian.var())
    flags = []
    if min(width, height) < 224:
        flags.append("Low resolution; use a larger photo for reliable analysis.")
    if brightness < 38:
        flags.append("Image is dark; use bright, indirect light.")
    elif brightness > 235:
        flags.append("Image is overexposed; avoid harsh light.")
    if sharpness < 15:
        flags.append("Image may be blurred or lack visible detail.")
    quality = dict(width=width, height=height, format=fmt, brightness=round(brightness, 1),
                   sharpness=round(sharpness, 1), warnings=flags, bytes=len(data))
    return image, quality
