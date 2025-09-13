from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from PIL import Image
from rest_framework import serializers

MAX_BYTES = 10 * 1024 * 1024
# Checked before decoding: a small file can claim to be enormous and use up the memory.
MAX_PIXELS = 25_000_000
# Higher, since a large JPEG can be decoded at a fraction of its size. Phones reach 50 megapixels.
MAX_JPEG_PIXELS = 60_000_000
MAX_SIDE = 1200
ORIENTATION = 0x0112
TURNS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


def _turn(image):
    """How to turn the photo upright, or None."""
    try:
        return TURNS.get(image.getexif().get(ORIENTATION))
    except Exception:
        # Some cameras write broken metadata. The picture itself is still good.
        return None


def _to_jpeg(file):
    """Re-encode the photo, so that nothing but its pixels is stored.

    Phones write the place a photo was taken into the file, and the photo may be of a student's
    home.
    """
    with Image.open(file, formats=["JPEG", "PNG", "WEBP"]) as image:
        limit = MAX_JPEG_PIXELS if image.format == "JPEG" else MAX_PIXELS
        if image.width * image.height > limit:
            raise serializers.ValidationError("This photo has too many pixels. Use a smaller one.")
        turn = _turn(image)
        # Does nothing for the other formats.
        image.draft("RGB", (MAX_SIDE, MAX_SIDE))
        mode = "RGBA" if image.has_transparency_data else "RGB"
        small = image if image.mode == mode else image.convert(mode)
        # Shrink before anything else, so that only one full-size copy is ever in memory.
        small.thumbnail((MAX_SIDE, MAX_SIDE))
        if turn is not None:
            small = small.transpose(turn)
        clean = Image.new("RGB", small.size, "white")
        clean.paste(small, mask=small.getchannel("A") if mode == "RGBA" else None)
    output = BytesIO()
    clean.save(output, "JPEG", quality=82, optimize=True)
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")


class PhotoField(serializers.FileField):
    def to_internal_value(self, data):
        file = super().to_internal_value(data)
        if file.size > MAX_BYTES:
            raise serializers.ValidationError("This photo is over 10 MB. Use a smaller one.")
        try:
            return _to_jpeg(file)
        except serializers.ValidationError:
            raise
        except Exception:
            # Pillow raises almost anything on a damaged file.
            raise serializers.ValidationError(
                "We can't read this photo. Use a JPEG, PNG or WebP file."
            ) from None

    def to_representation(self, value):
        # Without the host, unlike DRF: chat messages are built outside a request.
        return value.url if value else None
