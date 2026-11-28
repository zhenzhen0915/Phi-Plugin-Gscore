"""GsCore command registration and message adapter."""

import asyncio
import json

from gsuid_core.bot import Bot
from gsuid_core.data_store import get_res_path
from gsuid_core.help.utils import clean_plugin_help, register_help
from gsuid_core.models import Event
from gsuid_core.sv import SV, get_plugin_available_prefix
from gsuid_core.utils.plugins_config.gs_config import StringConfig
from gsuid_core.utils.plugins_config.models import GSC, GsIntConfig, GsStrConfig
from PIL import ImageOps

from .. import HOST_PLUGIN_NAME
from ..utils.avatars import AVATAR_SOURCE
from ..utils.branding import BRAND_LINE, PLUGIN_NAME, load_avatar
from ..utils.catalog import Catalog
from ..utils.cloud import CloudClient
from ..utils.commands import ALIASES, Context, Controller, Settings
from ..utils.covers import CoverCache
from ..utils.models import PhiError
from ..utils.service import PhiService
from ..utils.storage import Store

ROOT = get_res_path(PLUGIN_NAME)
CONFIG_DEFAULT: dict[str, GSC] = {
    "font_path": GsStrConfig("中文字体", "成绩图使用的中文 TTF/TTC 字体路径；留空搜索系统字体", ""),
    "illustrations": GsStrConfig("曲绘目录", "phi-plugin-ill 曲绘库目录，包含 ill 或 illLow 子目录", ""),
    "timeout": GsIntConfig("网络超时", "云存档请求超时秒数，5-120", 25),
    "update_cooldown": GsIntConfig("更新冷却", "同账号更新云存档的间隔秒数，0-3600", 30),
}
CONFIG = StringConfig(PLUGIN_NAME, ROOT / "config.json", CONFIG_DEFAULT)
sv = SV("Phi-Plugin 查询", pm=6)
games_sv = SV("Phi-Plugin 猜曲", pm=6, priority=10)
_controller: Controller | None = None
_initializing = asyncio.Lock()


def settings() -> Settings:
    return Settings.model_validate({key: CONFIG.get_config(key).data for key in CONFIG_DEFAULT})


async def controller() -> Controller:
    global _controller
    async with _initializing:
        if _controller is None:
            store, catalog = await asyncio.gather(
                asyncio.to_thread(Store, ROOT / "accounts"), asyncio.to_thread(Catalog.load)
            )
            options = settings()
            _controller = Controller(
                PhiService(store, CloudClient(options.timeout)),
                catalog,
                options,
                CoverCache(ROOT / "illustrations" / "illLow"),
                CoverCache(ROOT / "avatars", source=AVATAR_SOURCE),
            )
        else:
            _controller.settings = settings()
            _controller.service.cloud.timeout = _controller.settings.timeout
        return _controller


def context(ev: Event) -> Context:
    identity = json.dumps([ev.bot_id, ev.bot_self_id, ev.user_id], ensure_ascii=False)
    session = json.dumps(
        [ev.bot_id, ev.bot_self_id, ev.user_type, ev.user_id if ev.user_type == "direct" else ev.group_id]
    )
    return Context(identity, session, ev.user_type == "direct")


@sv.on_command(tuple(sorted(ALIASES, key=len, reverse=True)), block=True)
async def phigros_command(bot: Bot, ev: Event) -> None:
    async def send(message: str | bytes) -> None:
        await bot.send(message)

    try:
        app = await controller()
        await app.dispatch(ev.command, ev.text, context(ev), send)
    except PhiError as error:
        await bot.send(str(error))


@games_sv.on_command(("#ans", "#tip", "#open", "#出"), prefix=False, block=True)
async def game_control(bot: Bot, ev: Event) -> None:
    app = await controller()
    ctx = context(ev)
    if app.games.active(ctx.session) is None:
        return

    async def send(message: str | bytes) -> None:
        await bot.send(message)

    await app.dispatch(ev.command.lstrip("#"), ev.text, ctx, send)


@games_sv.on_message(prefix=False)
async def game_answer(bot: Bot, ev: Event) -> None:
    if _controller is None:
        return

    async def send(message: str | bytes) -> None:
        await bot.send(message)

    await _controller.passive(ev.raw_text, context(ev), send)


clean_plugin_help(BRAND_LINE)
clean_plugin_help(HOST_PLUGIN_NAME)
avatar = ImageOps.fit(load_avatar().convert("RGBA"), (100, 100))
register_help(HOST_PLUGIN_NAME, f"{get_plugin_available_prefix(HOST_PLUGIN_NAME)}帮助", avatar)
