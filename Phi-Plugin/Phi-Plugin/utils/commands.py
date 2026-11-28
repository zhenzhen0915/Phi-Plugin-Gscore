"""Bot-independent command controller."""

import asyncio
import hashlib
import math
import random
import re
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from .avatars import score_avatar
from .catalog import Catalog, normalize
from .covers import CoverCache
from .games import Games
from .login import TapLogin
from .models import LEVELS, Chart, PhiError, RatedRecord, Save, Song
from .profile import ChartProfile, chart_profile, load_votes
from .rating import best30, rate_records, suggestions
from .render import Renderer, grade
from .save_diff import save_changes
from .service import PhiService

Send = Callable[[str | bytes], Awaitable[None]]
ALIASES = {
    "help": "help",
    "帮助": "help",
    "bind": "bind",
    "绑定": "bind",
    "cnbind": "bind",
    "gbbind": "gbbind",
    "gbBind": "gbbind",
    "unbind": "unbind",
    "解绑": "unbind",
    "clean": "unbind",
    "login": "login",
    "登录": "login",
    "扫码登录": "login",
    "update": "update",
    "更新存档": "update",
    "b30": "b30",
    "rks": "b30",
    "pgr": "b30",
    "fc30": "fc30",
    "profile": "profile",
    "实力分析": "profile",
    "谱面实力分析": "profile",
    "best": "best",
    "best1": "best",
    "info": "info",
    "info1": "info",
    "info2": "info",
    "个人信息": "info",
    "score": "score",
    "单曲成绩": "score",
    "suggest": "suggest",
    "推分": "suggest",
    "hisb30": "history",
    "song": "song",
    "曲": "song",
    "chart": "chart",
    "alias": "alias",
    "别名": "alias",
    "ill": "ill",
    "曲绘": "ill",
    "table": "table",
    "定数表": "table",
    "rand": "rand",
    "随机": "rand",
    "randclg": "randclg",
    "search": "search",
    "检索": "search",
    "list": "list",
    "lvsco": "list",
    "lvscore": "list",
    "scolv": "list",
    "chap": "chap",
    "lmtacc": "lmtacc",
    "data": "data",
    "sign": "sign",
    "签到": "sign",
    "jrrp": "jrrp",
    "tipgame": "tipgame",
    "提示猜曲": "tipgame",
    "ltr": "ltr",
    "开字母": "ltr",
    "guess": "guess",
    "猜曲绘": "guess",
    "fib": "fib",
    "friberg": "fib",
    "tip": "tip",
    "ans": "ans",
    "答案": "ans",
    "open": "open",
    "出": "open",
}


@dataclass(frozen=True)
class Context:
    identity: str
    session: str
    private: bool


class Settings(BaseModel):
    font_path: str = ""
    illustrations: str = ""
    timeout: int = Field(default=25, ge=5, le=120)
    update_cooldown: int = Field(default=30, ge=0, le=3600)


def number_range(value: str, maximum: float = 20) -> tuple[float, float]:
    if re.fullmatch(r"\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?", value) is None:
        raise PhiError("范围格式错误，请使用 14.5 或 14-15。")
    parts = value.split("-")
    low, high = float(parts[0]), float(parts[-1])
    if not 0 <= low <= high <= maximum:
        raise PhiError(f"范围必须介于 0 到 {maximum:g}，下限不能高于上限。")
    return low, high


def song_argument(value: str) -> tuple[str, str]:
    match = re.search(r"\s+(?:-dif\s+)?(EZ|HD|IN|AT)$", value, re.IGNORECASE)
    return (value[: match.start()].strip(), match[1].upper()) if match else (value.strip(), "")


def record_line(item: RatedRecord) -> str:
    return (
        f"{item.song.name} [{item.chart.level} {item.chart.constant:.1f}] {item.record.score:,} | "
        f"{item.record.acc:.2f}% | {grade(item)} | {item.rks:.4f}"
    )


def random_challenge(catalog: Catalog, target: int) -> list[tuple[Song, Chart]]:
    buckets: dict[int, list[tuple[Song, Chart]]] = {}
    for song in catalog.songs:
        for chart in song.charts:
            level = math.floor(chart.constant)
            if level not in buckets:
                buckets[level] = []
            buckets[level].append((song, chart))
    values = list(buckets)
    random.shuffle(values)
    for level in values:
        random.shuffle(buckets[level])
    for first in values:
        for second in values:
            third = target - first - second
            if third not in buckets:
                continue
            for a in buckets[first]:
                for b in buckets[second]:
                    if a[0].id == b[0].id:
                        continue
                    c = next((pair for pair in buckets[third] if pair[0].id not in (a[0].id, b[0].id)), None)
                    if c is not None:
                        return [a, b, c]
    raise PhiError("没有可组成此总等级的三首不同曲目。")


def normalize_command(command: str) -> str:
    key = command.strip().casefold()
    if key in ALIASES:
        return ALIASES[key]
    for alias in sorted(ALIASES, key=len, reverse=True):
        if key.endswith(alias.casefold()):
            return ALIASES[alias]
    raise PhiError("未知命令，请发送 phi帮助。")


class Controller:
    def __init__(
        self,
        service: PhiService,
        catalog: Catalog,
        settings: Settings,
        covers: CoverCache | None = None,
        avatars: CoverCache | None = None,
    ) -> None:
        self.service = service
        self.catalog = catalog
        self.settings = settings
        self.covers = covers
        self.avatars = avatars
        self.games = Games(catalog)
        self.last_update: dict[str, float] = {}
        self.update_locks: dict[str, asyncio.Lock] = {}
        self.logins: set[str] = set()

    def renderer(self) -> Renderer:
        path = Path(self.settings.illustrations) if self.settings.illustrations else None
        cache = self.covers.directory if self.covers is not None else None
        return Renderer(self.settings.font_path, path, cache)

    async def ensure_covers(self, renderer: Renderer, songs: Iterable[str]) -> None:
        if self.covers is not None:
            missing = await asyncio.to_thread(
                lambda: [s for s in dict.fromkeys(songs) if renderer.cover_path(s) is None]
            )
            if missing:
                await self.covers.ensure(missing)

    async def dispatch(self, command: str, arguments: str, context: Context, send: Send) -> None:
        try:
            await self._dispatch(normalize_command(command), arguments.strip(), context, send)
        except PhiError as error:
            await send(str(error))

    async def _dispatch(self, cmd: str, args: str, ctx: Context, send: Send) -> None:
        if cmd == "help":
            renderer = await asyncio.to_thread(self.renderer)
            await send(await asyncio.to_thread(renderer.help))
        elif cmd in ("bind", "gbbind"):
            if not ctx.private:
                raise PhiError("请在私聊中发送 phi绑定 <SessionToken>。")
            parts = args.split()
            region = "gb" if cmd == "gbbind" else "cn"
            if parts and parts[0] in ("cn", "gb"):
                region = parts.pop(0)
            if len(parts) != 1:
                raise PhiError("用法：phi绑定 <25位 SessionToken>，国际服使用 phi gbBind <Token>。")
            save = await self.service.bind(ctx.identity, parts[0], region)
            await send(f"绑定成功：{save.nickname} · RKS {save.summary.rks:.4f}\n发送 phi b30 查看成绩。")
        elif cmd == "unbind":
            await self.service.unbind(ctx.identity)
            await send("已删除此账号的本地绑定、成绩和历史。")
        elif cmd == "login":
            await self.login(ctx, send)
        elif cmd == "update":
            await self.update(ctx, send)
        elif cmd in (
            "b30",
            "best",
            "fc30",
            "profile",
            "info",
            "score",
            "suggest",
            "history",
            "list",
            "chap",
            "lmtacc",
            "data",
        ):
            save = (await self.service.account(ctx.identity)).current
            await self.scores(cmd, args, ctx, save, send)
        elif cmd in ("song", "chart", "alias", "ill", "table", "rand", "randclg", "search"):
            await self.songs(cmd, args, send)
        elif cmd in ("tipgame", "ltr", "guess", "fib", "tip", "open", "ans"):
            await self.game(cmd, args, ctx, send)
        elif cmd in ("sign", "jrrp"):
            today = datetime.now(timezone(timedelta(hours=8))).date()
            if cmd == "jrrp":
                value = int(hashlib.sha256(f"{today}:{ctx.identity}".encode()).hexdigest(), 16) % 101
                await send(f"今日人品：{value}/100")
            else:
                reward = random.randint(5, 20)
                signed, balance = await self.service.sign(ctx.identity, today, reward)
                await send(
                    f"签到成功，获得 {reward} Notes，余额 {balance}。"
                    if signed
                    else f"今天已经签到，余额 {balance} Notes。"
                )

    async def update(self, ctx: Context, send: Send) -> None:
        if ctx.identity not in self.update_locks:
            self.update_locks[ctx.identity] = asyncio.Lock()
        async with self.update_locks[ctx.identity]:
            if ctx.identity in self.last_update:
                remaining = self.settings.update_cooldown - (time.monotonic() - self.last_update[ctx.identity])
                if remaining > 0:
                    raise PhiError(f"请在 {math.ceil(remaining)} 秒后再次更新。")
            update = await self.service.update(ctx.identity)
            self.last_update[ctx.identity] = time.monotonic()
            changes = await asyncio.to_thread(save_changes, update.before, update.after, self.catalog)
            try:
                renderer = await asyncio.to_thread(self.renderer)
            except PhiError as error:
                save = update.after
                await send(
                    f"存档已更新：{save.nickname} · RKS {save.summary.rks:.4f}\n存档时间 {save.updated_at}\n{error}"
                )
                return
            await self.ensure_covers(renderer, (change.song_id for change in changes))
            page_size = 12
            pages = max(1, math.ceil(len(changes) / page_size))
            for page in range(pages):
                rows = changes[page * page_size : (page + 1) * page_size]
                await send(await asyncio.to_thread(renderer.update_page, update, rows, len(changes), page + 1, pages))

    async def login(self, ctx: Context, send: Send) -> None:
        if not ctx.private:
            raise PhiError("请私聊发送 phi登录，使用 TapTap 扫码授权。")
        if ctx.identity in self.logins:
            raise PhiError("已有登录二维码等待确认，请先完成或等待过期。")
        self.logins.add(ctx.identity)
        try:
            login = TapLogin()
            code = await login.start()
            await send(await asyncio.to_thread(login.qr_image, code))
            await send(f"请使用 TapTap 扫描并确认登录，有效期 {min(code.expires_in, 180)} 秒。")
            deadline = time.monotonic() + min(code.expires_in, 180)
            while time.monotonic() < deadline:
                await asyncio.sleep(code.interval)
                token = await login.poll(code)
                if token is not None:
                    save = await self.service.bind(ctx.identity, token, "cn")
                    await send(f"登录成功：{save.nickname} · RKS {save.summary.rks:.4f}")
                    return
            await send("二维码已过期，请重新发送 phi登录。")
        finally:
            self.logins.discard(ctx.identity)

    async def scores(self, cmd: str, args: str, ctx: Context, save: Save, send: Send) -> None:
        if cmd == "profile":
            result = await asyncio.to_thread(self.profile, save)
            await send(result)
            return
        rated, unknown = rate_records(save.records, self.catalog)
        if cmd in ("b30", "fc30"):
            if args and (not args.isdigit() or int(args) > 72):
                raise PhiError("额外展示数量应为 0-72。")
            selected = save.model_copy(update={"records": [r for r in save.records if r.fc]}) if cmd == "fc30" else save
            result = best30(selected, self.catalog, int(args) if args else 0)
            renderer = await asyncio.to_thread(self.renderer)
            songs = (item.song.id for item in (*result.phi, *result.best, *result.overflow))
            _, avatar = await asyncio.gather(self.ensure_covers(renderer, songs), score_avatar(selected, self.avatars))
            profile = await asyncio.to_thread(lambda: chart_profile(rated, load_votes())) if cmd == "b30" else None
            await send(
                await asyncio.to_thread(
                    renderer.best30, selected, result, "FC 30" if cmd == "fc30" else "BEST 30", profile, avatar
                )
            )
        elif cmd == "best":
            if args and (not args.isdigit() or not 1 <= int(args) <= 99):
                raise PhiError("条数应为 1-99。")
            result = best30(save, self.catalog)
            lines = [f"{save.nickname} · RKS {result.rks:.4f}（存档 {save.summary.rks:.4f}）"]
            lines += [f"P{i + 1} {record_line(item)}" for i, item in enumerate(result.phi)]
            lines += [f"B{i + 1} {record_line(item)}" for i, item in enumerate(rated[: int(args) if args else 27])]
            if unknown:
                lines.append(f"{len(unknown)} 个谱面缺少定数，计算结果不完整。")
            await send("\n".join(lines))
        elif cmd == "score":
            name, level = song_argument(args)
            song = self.catalog.resolve(name)
            records = [r for r in rated if r.song.id == song.id and (not level or r.chart.level == level)]
            await send("\n".join(record_line(r) for r in records) if records else "该曲目 / 难度尚无成绩。")
        elif cmd == "info":
            result = best30(save, self.catalog)
            lines = [
                f"{save.nickname} · RKS {result.rks:.4f}（存档 {save.summary.rks:.4f}）",
                f"简介：{save.intro or '未设置'}",
                f"课题模式：{save.summary.challenge}",
            ]
            for level in LEVELS[:4]:
                records = [r for r in save.records if r.level == level]
                lines.append(
                    f"{level}  已玩 {len(records)}  FC {sum(r.fc for r in records)}  "
                    f"PHI {sum(r.acc == 100 for r in records)}"
                )
            if unknown:
                lines.append(f"有 {len(unknown)} 个谱面缺少定数。")
            await send("\n".join(lines))
        elif cmd == "suggest":
            if args and re.fullmatch(r"\d+(?:\.\d+)?", args) is None:
                raise PhiError("用法：phi suggest [增量]，例如 phi suggest 0.01。")
            gain = float(args) if args else 0.01
            if not 0.001 <= gain <= 1:
                raise PhiError("增量应介于 0.001 到 1。")
            if unknown:
                raise PhiError("有谱面缺少定数，暂不能准确推分，请先更新曲库。")
            result = await asyncio.to_thread(suggestions, save, self.catalog, gain)
            lines = [f"单谱提升使计算 RKS 增加至少 {gain:g}："]
            lines += [
                f"{s.song.name} [{s.chart.level} {s.chart.constant:.1f}] "
                f"{s.current_acc:.2f}% → {s.target_acc:.2f}%（+{s.gain:.4f}）"
                for s in result
            ]
            await send("\n".join(lines) if result else "没有能单谱达到此目标的谱面。")
        elif cmd == "history":
            previous = (await self.service.account(ctx.identity)).previous
            if previous is None:
                raise PhiError("尚无上一份存档；下次云存档发生变化并更新后即可对比。")
            before = {(r.song_id, r.level): r for r in previous.records}
            changed = [
                r
                for r in rated
                if (r.song.id, r.chart.level) not in before or r.record != before[(r.song.id, r.chart.level)]
            ]
            delta = best30(save, self.catalog).rks - best30(previous, self.catalog).rks
            await send(
                f"RKS 变化 {delta:+.4f} · 变化谱面 {len(changed)}\n" + "\n".join(record_line(r) for r in changed[:30])
            )
        elif cmd == "lmtacc":
            if not args or re.fullmatch(r"\d+(?:\.\d+)?", args) is None or not 0 <= float(args) <= 100:
                raise PhiError("用法：phi lmtacc <0-100>。")
            filtered = save.model_copy(update={"records": [r for r in save.records if r.acc >= float(args)]})
            await send(f"最低 ACC {float(args):.2f}% · RKS {best30(filtered, self.catalog).rks:.4f}")
        elif cmd == "data":
            await send(
                "Data："
                + (
                    " / ".join(f"{n} {u}" for n, u in zip(save.money, ("KB", "MB", "GB", "TB", "PB")))
                    if save.money
                    else "无数据"
                )
            )
        else:
            filtered = (
                self.filter_records(rated, args)
                if cmd == "list"
                else [r for r in rated if normalize(args) in normalize(r.song.chapter)]
            )
            if cmd == "chap" and not args:
                await send("章节：\n" + "\n".join(sorted({s.chapter for s in self.catalog.songs if s.chapter})))
                return
            await send(
                f"共 {len(filtered)} 个谱面，展示前 50 个：\n" + "\n".join(record_line(r) for r in filtered[:50])
                if filtered
                else "没有符合条件的成绩。"
            )

    def profile(self, save: Save) -> bytes:
        rated, _ = rate_records(save.records, self.catalog)
        result: ChartProfile = chart_profile(rated, load_votes())
        return self.renderer().profile(save, result)

    @staticmethod
    def filter_records(records: list[RatedRecord], args: str) -> list[RatedRecord]:
        tokens = args.split()
        dif, acc = (0.0, 20.0), (0.0, 100.0)
        levels: set[str] = set()
        grades: set[str] = set()
        i = 0
        while i < len(tokens):
            token = tokens[i].upper()
            if token in ("-DIF", "-ACC"):
                if i + 1 == len(tokens):
                    raise PhiError("-dif / -acc 后需要范围。")
                if token == "-DIF":
                    dif = number_range(tokens[i + 1])
                else:
                    acc = number_range(tokens[i + 1], 100)
                i += 2
                continue
            if token in LEVELS:
                levels.add(token)
            elif token in ("PHI", "FC", "V", "S", "A", "B", "C", "F"):
                grades.add(token)
            elif re.fullmatch(r"\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?", token):
                dif = number_range(token)
            else:
                raise PhiError("筛选格式：phi list -dif 14-15 -acc 98-100 IN FC。")
            i += 1
        return [
            r
            for r in records
            if dif[0] <= r.chart.constant <= dif[1]
            and acc[0] <= r.record.acc <= acc[1]
            and (not levels or r.chart.level in levels)
            and (not grades or grade(r) in grades or "FC" in grades and r.record.fc)
        ]

    async def songs(self, cmd: str, args: str, send: Send) -> None:
        if cmd in ("song", "chart", "alias", "ill"):
            name, level = song_argument(args)
            song = self.catalog.resolve(name)
            if cmd == "ill":
                renderer = await asyncio.to_thread(self.renderer)
                await self.ensure_covers(renderer, (song.id,))
                cover = await asyncio.to_thread(renderer.cover, song.id)
                if cover is None:
                    raise PhiError("暂时无法取得曲绘，请稍后重试，或在配置中设置 illustrations 曲绘目录。")
                await send(await asyncio.to_thread(renderer.encode, cover))
            elif cmd == "alias":
                await send(f"{song.name} 的别名：\n" + (" / ".join(song.aliases) or "暂无"))
            else:
                charts = [c for c in song.charts if not level or c.level == level]
                if cmd == "chart" and not level:
                    charts = [c for c in song.charts if c.level == "IN"]
                if not charts:
                    raise PhiError("该曲目没有此难度。")
                await send(
                    f"{song.name}\n曲师：{song.composer}\n画师：{song.illustrator}\n"
                    f"BPM：{song.bpm} · 时长：{song.length}\n章节：{song.chapter}\n"
                    + "\n".join(f"{c.level} {c.constant:.1f} · 谱师 {c.charter}" for c in charts)
                )
        elif cmd in ("table", "rand"):
            tokens = args.split()
            dif = (0.0, 20.0)
            level = ""
            for token in tokens:
                if token.upper() in LEVELS[:4]:
                    level = token.upper()
                else:
                    dif = number_range(token)
            charts = [
                (s, c)
                for s in self.catalog.songs
                for c in s.charts
                if dif[0] <= c.constant <= dif[1] and (not level or c.level == level)
            ]
            if not charts:
                raise PhiError("没有符合条件的谱面。")
            if cmd == "rand":
                song, chart = random.choice(charts)
                await send(f"随机选曲：{song.name} [{chart.level} {chart.constant:.1f}] · {song.composer}")
            else:
                if not args:
                    raise PhiError("用法：phi table <定数或范围> [IN]。")
                await send(
                    f"共 {len(charts)} 个谱面，展示前 80 个：\n"
                    + "\n".join(
                        f"{s.name} [{c.level} {c.constant:.1f}]"
                        for s, c in sorted(charts, key=lambda pair: (-pair[1].constant, pair[0].name))[:80]
                    )
                )
        elif cmd == "randclg":
            if args and (not args.isdigit() or not 3 <= int(args) <= 51):
                raise PhiError("课题总等级应为 3-51。")
            target = int(args) if args else 45
            challenge = await asyncio.to_thread(random_challenge, self.catalog, target)
            await send(
                f"课题总等级 {target}：\n" + "\n".join(f"{s.name} [{c.level} {c.constant:.1f}]" for s, c in challenge)
            )
        elif cmd == "search":
            parts = args.split(maxsplit=1)
            if len(parts) != 2 or parts[0] not in ("bpm", "dif", "name"):
                raise PhiError("用法：phi search bpm 180-200 / dif 15-16 / name 曲名。")
            if parts[0] == "name":
                songs = self.catalog.search(parts[1])
            else:
                low, high = number_range(parts[1], 1000 if parts[0] == "bpm" else 20)
                songs = (
                    [s for s in self.catalog.songs if any(low <= c.constant <= high for c in s.charts)]
                    if parts[0] == "dif"
                    else [
                        s
                        for s in self.catalog.songs
                        if any(low <= float(n) <= high for n in re.findall(r"\d+(?:\.\d+)?", s.bpm))
                    ]
                )
            await send(
                f"共 {len(songs)} 首，展示前 50 首：\n" + "\n".join(f"{s.name} · BPM {s.bpm}" for s in songs[:50])
                if songs
                else "未找到符合条件的曲目。"
            )

    async def game(self, cmd: str, args: str, ctx: Context, send: Send) -> None:
        if cmd == "ans":
            await send(self.games.finish(ctx.session))
            return
        if cmd in ("tip", "open"):
            game = self.games.active(ctx.session)
            if game is None:
                raise PhiError("本会话没有进行中的游戏。")
            if cmd == "open":
                if game.kind != "letter" or len(args) != 1:
                    raise PhiError("开字母游戏中使用 phi open <单个字符>。")
                game.opened.add(args.casefold())
                await send(game.masked())
            else:
                hint = game.hints[min(game.hint_index, len(game.hints) - 1)]
                game.hint_index += 1
                await send(hint)
            return
        if cmd == "guess":
            renderer = await asyncio.to_thread(self.renderer)
            available = await asyncio.to_thread(
                lambda: [s for s in self.catalog.songs if renderer.cover_path(s.id) is not None]
            )
            if not available and self.covers is not None:
                candidates = random.sample(self.catalog.songs, min(6, len(self.catalog.songs)))
                ready = await self.covers.ensure(song.id for song in candidates)
                available = [song for song in candidates if song.id in ready]
            if not available:
                raise PhiError("暂时无法取得猜曲绘所需的图片，请稍后重试或配置 illustrations 曲绘目录。")
            game = self.games.start(ctx.session, "cover", available)
            cover = await asyncio.to_thread(renderer.cover, game.song.id)
            if cover is None:
                raise PhiError("曲绘文件已移除，请发送 phi ans 结束后重试。")
            width, height = cover.size
            crop = cover.crop((width // 3, height // 3, width // 3 + width // 5, height // 3 + height // 5)).resize(
                (300, 300)
            )
            await send(await asyncio.to_thread(renderer.encode, crop))
            await send("猜曲绘：直接回复曲名，phi ans 结束。")
        else:
            game = self.games.start(ctx.session, "tip" if cmd == "tipgame" else "letter" if cmd == "ltr" else "fib")
            await send(
                "提示猜曲：" + game.hints[0]
                if cmd == "tipgame"
                else "开字母：" + game.masked()
                if cmd == "ltr"
                else "猜曲比较：回复曲名，比较章节、曲师、BPM 和 IN 定数；共 10 次。↑ 表示答案更高。"
            )

    async def passive(self, text: str, ctx: Context, send: Send) -> None:
        reply = self.games.guess(ctx.session, text.strip())
        if reply is not None:
            await send(reply)
