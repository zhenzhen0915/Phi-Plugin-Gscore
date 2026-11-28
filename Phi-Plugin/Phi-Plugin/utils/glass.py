"""Soft artwork backgrounds and frosted panels for the score images."""

from collections.abc import Sequence
from functools import lru_cache

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Color = str | tuple[int, int, int, int]


@lru_cache(maxsize=48)
def rounded_mask(size: tuple[int, int], radius: int, stroke: int = 0) -> Image.Image:
    sampling = 3
    mask = Image.new("L", (size[0] * sampling, size[1] * sampling))
    draw = ImageDraw.Draw(mask)
    box = 0, 0, mask.width - 1, mask.height - 1
    if stroke:
        draw.rounded_rectangle(box, radius * sampling, outline=255, width=stroke * sampling)
    else:
        draw.rounded_rectangle(box, radius * sampling, fill=255)
    return mask.resize(size, Image.Resampling.LANCZOS)


def backdrop(size: tuple[int, int], artwork: Image.Image | None = None, scale: int = 1) -> Image.Image:
    width, height = size
    small = (max(1, width // 4), max(1, height // 4))
    sw, sh = small
    gradient = Image.linear_gradient("L").resize(small)
    base = ImageOps.colorize(gradient, "#13283d", "#0b1227")
    if artwork is not None:
        band_height = min(sh, sw * 3 // 4)
        band = ImageOps.fit(artwork.convert("RGB"), (sw, band_height)).filter(ImageFilter.GaussianBlur(7 * scale))
        fade = ImageOps.invert(Image.linear_gradient("L")).resize(band.size).point(lambda value: int(value * 0.48))
        base.paste(band, (0, 0), fade)

    light = Image.new("RGBA", small)
    draw = ImageDraw.Draw(light)
    for y in range(0, sh, sw * 2):
        draw.ellipse((-sw // 2, y - sw // 3, sw // 2, y + sw // 2), fill=(49, 173, 195, 83))
        draw.ellipse((sw // 2, y + sw // 5, sw * 3 // 2, y + sw), fill=(124, 104, 224, 79))
    soft = light.filter(ImageFilter.GaussianBlur(max(1, sw // 7)))
    base = Image.alpha_composite(base.convert("RGBA"), soft).convert("RGB")
    return base.resize(size, Image.Resampling.BICUBIC)


def panel(
    image: Image.Image,
    box: tuple[int, int, int, int],
    radius: int = 24,
    tint: tuple[str, str] = ("#354a63", "#17233a"),
    scale: int = 1,
) -> None:
    left, top, right, bottom = box
    tile = image.crop(box).filter(ImageFilter.GaussianBlur(10 * scale))
    gradient = Image.linear_gradient("L").resize((1, bottom - top)).resize(tile.size)
    tile = Image.blend(tile, ImageOps.colorize(gradient, *tint), 0.48)
    mask = rounded_mask(tile.size, radius)
    image.paste(tile, (left, top), mask)
    outline = rounded_mask(tile.size, radius, scale).point([round(value * 66 / 255) for value in range(256)])
    image.paste((212, 232, 255), (left, top, right, bottom), outline)
    edge = ImageDraw.Draw(image, "RGBA")
    edge.line((left + radius, top + scale, right - radius, top + scale), fill=(227, 246, 255, 69), width=scale)


def rounded_art(image: Image.Image, source: Image.Image, box: tuple[int, int, int, int], radius: int) -> None:
    left, top, right, bottom = box
    size = right - left, bottom - top
    mask = rounded_mask(size, radius)
    artwork = ImageOps.fit(source, size, Image.Resampling.LANCZOS)
    if "A" in artwork.getbands():
        mask = ImageChops.multiply(mask, artwork.getchannel("A"))
    image.paste(artwork.convert("RGB"), (left, top), mask)


class ScoreCanvas:
    """Draw at a higher resolution while keeping score layout coordinates readable."""

    def __init__(self, width: int, height: int, artwork: Image.Image | None = None, scale: int = 2) -> None:
        self.width, self.height, self.scale = width, height, scale
        self.image = backdrop((width * scale, height * scale), artwork, scale)
        self.ink = ImageDraw.Draw(self.image, "RGBA")

    def pixel_box(self, box: Box) -> tuple[int, int, int, int]:
        left, top, right, bottom = box
        return round(left * self.scale), round(top * self.scale), round(right * self.scale), round(bottom * self.scale)

    def text(self, point: Point, value: str, font: ImageFont.FreeTypeFont, fill: Color, anchor: str | None) -> None:
        x, y = point
        self.ink.text((x * self.scale, y * self.scale), value, font=font, fill=fill, anchor=anchor)

    def line(self, box: Box, fill: Color, width: int = 1) -> None:
        self.ink.line(self.pixel_box(box), fill=fill, width=width * self.scale)

    def rectangle(self, box: Box, fill: Color) -> None:
        self.ink.rectangle(self.pixel_box(box), fill=fill)

    def rounded_rectangle(self, box: Box, radius: int, fill: Color) -> None:
        left, top, right, bottom = self.pixel_box(box)
        color = ImageColor.getrgb(fill) if isinstance(fill, str) else fill
        alpha = color[3] if len(color) == 4 else 255
        mask = rounded_mask((right - left + 1, bottom - top + 1), radius * self.scale)
        if alpha != 255:
            mask = mask.point([round(value * alpha / 255) for value in range(256)])
        self.image.paste(color[:3], (left, top, right + 1, bottom + 1), mask)

    def ellipse(self, box: Box, fill: Color, outline: Color | None = None, width: int = 1) -> None:
        self.ink.ellipse(self.pixel_box(box), fill=fill, outline=outline, width=width * self.scale)

    def polygon(self, points: Sequence[Point], fill: Color | None = None, outline: Color | None = None) -> None:
        scaled = [(x * self.scale, y * self.scale) for x, y in points]
        self.ink.polygon(scaled, fill=fill, outline=outline, width=self.scale)

    def panel(self, box: Box, radius: int = 24, tint: tuple[str, str] = ("#354a63", "#17233a")) -> None:
        panel(self.image, self.pixel_box(box), radius * self.scale, tint, self.scale)

    def art(self, source: Image.Image, box: Box, radius: int) -> None:
        rounded_art(self.image, source, self.pixel_box(box), radius * self.scale)

    def output(self, width: int) -> Image.Image:
        return self.image.resize((width, round(width * self.height / self.width)), Image.Resampling.LANCZOS)
