"""Render the chapter 7 quiz instructions on the verified notebook sprite."""

from hashlib import sha256
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont


QUIZ_FOOTER_SPRITE = 7929
QUIZ_FOOTER_TEXT = "PULAR: próxima. DORMIR: encerrar."
# The original foreground is wholly within this white, unruled band.
_FOOTER_RECT = (55, 86, 236, 95)
_FOOTER_SOURCE_SHA256 = "900d3a8b10a0beaa54697d0c69bebb6649a15dff863aecfe057e417d7a1e9f9b"
_PAPER = (255, 255, 255, 255)
_INK = (0, 0, 170, 255)


def render_quiz_footer(original, font_source):
    """Replace only the footer; preserve the artwork and alpha channel."""
    im = original.convert("RGBA")
    if im.size != (239, 121) or (
        sha256(im.crop(_FOOTER_RECT).tobytes()).hexdigest() != _FOOTER_SOURCE_SHA256
    ):
        raise ValueError("unexpected stock chapter 7 quiz footer sprite")

    if isinstance(font_source, BytesIO):
        font_source.seek(0)
    font = ImageFont.truetype(font_source, 17)
    # The original TextVenture font has no ó glyph. Use its o and the
    # two-pixel acute accent that fits above it on the notebook's grid.
    before, after = QUIZ_FOOTER_TEXT.split("ó", 1)
    base = before + "o" + after
    left, top, right, bottom = font.getbbox(base)
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), base, font=font, fill=255)

    x, y, end_x, end_y = _FOOTER_RECT
    width, height = end_x - x, end_y - y
    if mask.width > width:
        raise ValueError("localized quiz footer exceeds the source width")
    mask = mask.resize((mask.width, height), Image.Resampling.LANCZOS)
    mask = mask.point(lambda value: 255 if value >= 105 else 0)
    start_o = round(font.getlength(before) - left)
    end_o = round(font.getlength(before + "o") - left)
    accent_x = (start_o + end_o) // 2
    if not 0 <= start_o <= accent_x < accent_x + 1 < end_o <= mask.width:
        raise ValueError("unexpected width for the accented quiz footer glyph")
    accent = ((accent_x, 1), (accent_x + 1, 0))
    if any(mask.getpixel(pixel) for pixel in accent):
        raise ValueError("quiz footer accent would overlap the stock font")
    for pixel in accent:
        mask.putpixel(pixel, 255)
    bounds = mask.getbbox()
    if bounds is None:
        raise ValueError("missing localized quiz footer glyphs")
    mask = mask.crop(bounds)

    im.paste(_PAPER, _FOOTER_RECT)
    im.paste(_INK, (end_x - mask.width, end_y - mask.height), mask)
    return im
