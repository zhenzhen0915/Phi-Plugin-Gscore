"""Build a portable plugin ZIP containing source and bundled metadata only."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "Phi-Plugin"


def main() -> None:
    destination = ROOT / "dist" / "Phi-Plugin-0.1.0.zip"
    destination.parent.mkdir(exist_ok=True)
    files = [
        p
        for p in PLUGIN.rglob("*")
        if p.is_file()
        and not any(part in ("__pycache__", ".ruff_cache", "build") or part.endswith(".egg-info") for part in p.parts)
        and p.suffix != ".pyc"
    ]
    with ZipFile(destination, "w", compression=ZIP_DEFLATED) as zipped:
        for path in sorted(files):
            zipped.write(path, path.relative_to(ROOT).as_posix())
    print(f"{destination} ({len(files)} files)")


if __name__ == "__main__":
    main()
