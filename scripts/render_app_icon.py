from __future__ import annotations

import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ZIP = Path("/Users/gtjunshi/Downloads/MOS_Icon_Kit.zip")
OUT = ROOT / "assets" / "app_icon.png"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SOURCE_ZIP) as archive:
        data = archive.read("MOS_Icon_Kit/source/MOS_icon_master_1024_preview_rounded.png")
    OUT.write_bytes(data)
    print(OUT)


if __name__ == "__main__":
    main()
