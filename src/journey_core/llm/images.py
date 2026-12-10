"""Screenshots sized for the model.

A phone screenshot is far larger than the model needs to read a screen. Sending a smaller
JPEG means less to upload and fewer tokens per turn. The full-size original is still what
gets saved for people to look at; only the model's copy is shrunk (journey_core.imaging).
"""

from journey_core.imaging import shrink_to_jpeg


def for_model(png: bytes, max_side: int) -> tuple[bytes, str]:
    """(image bytes, media type) of `png` sized so its longest side is at most `max_side`
    pixels (0 = as it is). An image that cannot be shrunk goes out unchanged."""
    small = shrink_to_jpeg(png, max_side)
    if small is not None:
        return small, "image/jpeg"
    # sent as it came: say what it is (a JPEG starts with FF D8), not what it is called
    return png, "image/jpeg" if png[:2] == b"\xff\xd8" else "image/png"
