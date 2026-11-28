"""Load the Phigros avatar selected in the bound player's save."""

import asyncio
from functools import cache
from pathlib import Path

from PIL import Image

from .catalog import RESOURCE_PATH
from .covers import ArtworkSource, CoverCache, CoverIndex
from .models import Save

AVATAR_ALIASES = {"Cipher : /2&//<|0": "Cipher1", "Oblivion: PHIN": "OblivionPHIN"}
DEFAULT_AVATAR = "Introduction"


@cache
def load_avatar_index() -> CoverIndex:
    return CoverIndex.model_validate_json((RESOURCE_PATH / "avatar_index.json").read_bytes())


AVATAR_SOURCE = ArtworkSource("Catrong/phi-plugin", "resources/html/avatar", load_avatar_index)


def read_avatar(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as source:
            return source.convert("RGBA")
    except OSError:
        return None


async def score_avatar(save: Save, avatars: CoverCache | None) -> Image.Image | None:
    if avatars is None:
        return None
    index = avatars.source.load_index()
    names = (save.avatar, save.summary.avatar, DEFAULT_AVATAR)
    candidates = (AVATAR_ALIASES.get(name, name) for name in names)
    avatar = next((name for name in candidates if name in index.covers), None)
    if avatar is None or avatar not in await avatars.ensure((avatar,), budget=7, verify_existing=True):
        return None
    return await asyncio.to_thread(read_avatar, avatars.path(avatar))
