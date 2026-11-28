"""Soft artwork backgrounds and frosted panels for the score images."""

from PIL import Image, ImageDraw, ImageFilter, ImageOps


def backdrop(size: tuple[int, int], artwork: Image.Image | None = None) -> Image.Image:
    width, height = size
    small = (max(1, width // 4), max(1, height // 4))
    sw, sh = small
    gradient = Image.linear_gradient("L").resize(small)
    base = ImageOps.colorize(gradient, "#13283d", "#0b1227")
    if artwork is not None:
        band_height = min(sh, sw * 3 // 4)
        band = ImageOps.fit(artwork.convert("RGB"), (sw, band_height)).filter(ImageFilter.GaussianBlur(7))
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
) -> None:
    left, top, right, bottom = box
    tile = image.crop(box).filter(ImageFilter.GaussianBlur(10))
    gradient = Image.linear_gradient("L").resize((1, bottom - top)).resize(tile.size)
    tile = Image.blend(tile, ImageOps.colorize(gradient, *tint), 0.48)
    mask = Image.new("L", tile.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tile.width - 1, tile.height - 1), radius, fill=255)
    image.paste(tile, (left, top), mask)
    edge = ImageDraw.Draw(image, "RGBA")
    edge.rounded_rectangle((left, top, right - 1, bottom - 1), radius, outline=(212, 232, 255, 66), width=1)
    edge.line((left + radius, top + 1, right - radius, top + 1), fill=(227, 246, 255, 69), width=1)


def rounded_art(image: Image.Image, source: Image.Image, box: tuple[int, int, int, int], radius: int) -> None:
    left, top, right, bottom = box
    size = right - left, bottom - top
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=255)
    image.paste(ImageOps.fit(source, size), (left, top), mask)
