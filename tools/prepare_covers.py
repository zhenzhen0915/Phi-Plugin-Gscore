"""Install the indexed curve illustrations after cloning the plugin."""

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESOURCE_PATH = ROOT / "Phi-Plugin" / "Phi-Plugin" / "resources"
sys.path.insert(0, str(RESOURCE_PATH.parent))


async def main(output: Path, proxy: str | None, source: Path | None) -> None:
    from utils.covers import CoverCache, load_cover_index

    index = load_cover_index()
    cache = CoverCache(output, proxy=proxy)
    if source is not None:
        local_covers = source / "illLow"
        if not local_covers.is_dir():
            raise SystemExit(f"找不到曲绘目录 {local_covers}")
        ready = cache.existing(index.covers, verify=True)
        for song_id, expected in index.covers.items():
            path = local_covers / f"{song_id}.png"
            if song_id not in ready and path.is_file():
                cache.install(song_id, path.read_bytes(), expected)
    print(f"正在检查 {len(index.covers)} 张曲绘 · {output}", flush=True)
    ready = await cache.ensure(index.covers, budget=None, verify_existing=True)
    print(f"曲绘已就绪 {len(ready)}/{len(index.covers)} · {output}")
    remaining = index.covers.keys() - ready
    if remaining:
        raise SystemExit(f"还有 {len(remaining)} 张下载失败，检查网络或 --proxy 后重试即可补齐。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", help="HTTP 代理地址")
    parser.add_argument("--source", type=Path, help="可选的本地 phi-plugin-ill 目录")
    parser.add_argument("--output", type=Path, default=RESOURCE_PATH / "illLow", help="要写入的 illLow 目录")
    options = parser.parse_args()
    asyncio.run(main(options.output, options.proxy, options.source))
