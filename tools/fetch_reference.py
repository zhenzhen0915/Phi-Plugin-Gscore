"""Download only the upstream source files used for the port."""

import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reference" / "sources"
PHI_REF = "295e32a026f83ec6d06cd442459e00846ad633d5"
PHI = [
    "LICENSE",
    "lib/AES.js",
    "lib/ByteReader.js",
    "lib/GameRecord.js",
    "lib/GameProgress.js",
    "lib/GameUser.js",
    "lib/Summary.js",
    "lib/SaveManager.js",
    "lib/PhigrosUser.js",
    "lib/TapTap/TapTapHelper.js",
    "lib/TapTap/LCHelper.js",
    "model/game/fCompute.js",
    "model/save/Save.js",
    "resources/info/info.csv",
    "resources/info/infolist.json",
    "resources/info/nicklist.yaml",
    "resources/info/chaplist.yaml",
    "config/default_config/config.yaml",
    "model/game/getInfo.js",
    "lib/TapTap/CompleteQRCodeData.js",
]
CORE = [
    ".agents/skills/gscore-plugin-development/SKILL.md",
    "gsuid_core/sv.py",
    "gsuid_core/models.py",
    "gsuid_core/bot.py",
    "gsuid_core/server.py",
    "gsuid_core/utils/plugins_config/gs_config.py",
    "gsuid_core/utils/plugins_config/models.py",
    "gsuid_core/data_store.py",
    ".agents/skills/gscore-plugin-development/references/01-plugin-basics.md",
    ".agents/skills/gscore-plugin-development/references/02-sv-and-triggers.md",
    ".agents/skills/gscore-plugin-development/references/03-messaging.md",
    ".agents/skills/gscore-plugin-development/references/08-help-system.md",
    "gsuid_core/help/utils.py",
]


def fetch(item):
    repo, branch, filename = item
    url = f"https://raw.githubusercontent.com/{repo}/{branch}/{filename}"
    request = urllib.request.Request(url, headers={"User-Agent": "Phigros-GsCore-port"})
    destination = ROOT / repo.split("/")[-1] / filename
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file():
        return f"exists {filename}"
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            result = response.read()
        destination.write_bytes(result)
        return f"ok {filename}"
    except Exception as error:
        return f"failed {filename}: {error}"


if __name__ == "__main__":
    items = [("Catrong/phi-plugin", PHI_REF, p) for p in PHI]
    items += [("Genshin-bots/gsuid_core", "master", p) for p in CORE]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for result in pool.map(fetch, items):
            print(result, flush=True)
