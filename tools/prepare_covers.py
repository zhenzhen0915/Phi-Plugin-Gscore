"""Install catalog illustrations from the author's pinned GitHub resource tree."""

import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import httpx
from PIL import Image
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Phi-Plugin" / "Phi-Plugin"))


class TreeEntry(BaseModel):
    path: str
    type: str
    sha: str
    size: int = 0


def git_hash(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def main(proxy: str | None, source: Path) -> None:
    from utils.catalog import RESOURCE_PATH, Catalog

    revision = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"], check=True, capture_output=True, encoding="utf-8"
    ).stdout.strip()
    listing = subprocess.run(
        ["git", "-C", str(source), "ls-tree", "-r", "-z", "HEAD", "illLow"],
        check=True,
        capture_output=True,
        encoding="utf-8",
    ).stdout
    entries: list[TreeEntry] = []
    for line in listing.split("\0"):
        if line:
            metadata, path = line.split("\t", 1)
            _, kind, sha = metadata.split()
            entries.append(TreeEntry(path=path, type=kind, sha=sha))
    with httpx.Client(timeout=25, proxy=proxy, trust_env=False) as client:
        available = {
            Path(entry.path).stem: entry
            for entry in entries
            if entry.type == "blob" and entry.path.startswith("illLow/") and Path(entry.path).suffix == ".png"
        }
        songs = Catalog.load().songs
        selected = [available[song.id] for song in songs if song.id in available]
        missing = [song.id for song in songs if song.id not in available]
        destination = RESOURCE_PATH / "illLow"
        destination.mkdir(exist_ok=True)

        def download(entry: TreeEntry) -> str:
            path = destination / Path(entry.path).name
            if path.is_file() and git_hash(path.read_bytes()) == entry.sha:
                return path.name
            response = client.get(
                f"https://raw.githubusercontent.com/Catrong/phi-plugin-ill/{revision}/{quote(entry.path)}"
            )
            response.raise_for_status()
            data = response.content
            if git_hash(data) != entry.sha:
                raise ValueError(f"Illustration checksum mismatch: {entry.path}")
            with Image.open(BytesIO(data)) as image:
                image.verify()
            path.write_bytes(data)
            return path.name

        print(f"Installing {len(selected)} illustrations, {len(missing)} absent; commit {revision}", flush=True)
        with ThreadPoolExecutor(max_workers=6) as pool:
            for count, _ in enumerate(pool.map(download, selected), 1):
                if count % 25 == 0 or count == len(selected):
                    print(f"Illustrations {count}/{len(selected)}", flush=True)
        manifest = {
            "repository": "Catrong/phi-plugin-ill",
            "commit": revision,
            "installed": len(selected),
            "missing": missing,
        }
        (RESOURCE_PATH / "illustrations.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if missing:
            print("Missing IDs: " + ", ".join(missing), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--proxy")
    parser.add_argument("--source", type=Path, default=ROOT / "reference" / "illrepo")
    options = parser.parse_args()
    main(options.proxy, options.source)
