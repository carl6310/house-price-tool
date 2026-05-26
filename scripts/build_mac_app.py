from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "房价整理工作台.app"
MACOS_DIR = APP_PATH / "Contents" / "MacOS"
RESOURCES_DIR = APP_PATH / "Contents" / "Resources"
ICONSET_DIR = ROOT / "build" / "HousePriceTool.iconset"
FRONTEND_DIR = ROOT / "frontend"
FRONTEND_DIST = FRONTEND_DIR / "dist"


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _make_icon() -> None:
    ICONSET_DIR.mkdir(parents=True, exist_ok=True)
    icon_source = ROOT / "assets" / "app_icon.png"
    if icon_source.exists():
        base = Image.open(icon_source).convert("RGBA").resize((1024, 1024), Image.Resampling.LANCZOS)
    else:
        base = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        draw = ImageDraw.Draw(base)

        draw.rounded_rectangle((84, 84, 940, 940), radius=210, fill="#F5F8FA")
        draw.rounded_rectangle((120, 120, 904, 904), radius=178, outline="#D8E2EA", width=10)
        draw.rounded_rectangle((224, 240, 800, 792), radius=42, fill="#FFFFFF", outline="#C7D5DF", width=8)
        for x in (352, 480, 608):
            draw.line((x, 268, x, 764), fill="#D8E2EA", width=5)
        for y in range(360, 752, 82):
            draw.line((252, y, 772, y), fill="#D8E2EA", width=5)
        draw.rounded_rectangle((252, 288, 772, 352), radius=18, fill="#087A7D")

        label_font = _font(176)
        text = "价"
        bbox = draw.textbbox((0, 0), text, font=label_font)
        draw.text(
            ((1024 - (bbox[2] - bbox[0])) / 2, 518 - (bbox[3] - bbox[1]) / 2),
            text,
            font=label_font,
            fill="#0C4A5B",
        )

    sizes = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    for name, size in sizes.items():
        base.resize((size, size), Image.Resampling.LANCZOS).save(ICONSET_DIR / name)

    subprocess.run(
        ["iconutil", "-c", "icns", str(ICONSET_DIR), "-o", str(RESOURCES_DIR / "AppIcon.icns")],
        check=True,
    )


def _build_frontend() -> None:
    if not (FRONTEND_DIR / "package.json").exists():
        raise FileNotFoundError(f"missing frontend package.json: {FRONTEND_DIR}")

    if not shutil.which("npm"):
        raise RuntimeError("npm is required to build the pywebview frontend")

    if not (FRONTEND_DIR / "node_modules").exists():
        subprocess.run(["npm", "ci"], cwd=FRONTEND_DIR, check=True)

    subprocess.run(["npm", "run", "build"], cwd=FRONTEND_DIR, check=True)


def build_app() -> None:
    _build_frontend()
    if APP_PATH.exists():
        shutil.rmtree(APP_PATH)
    MACOS_DIR.mkdir(parents=True)
    RESOURCES_DIR.mkdir(parents=True)

    plist = {
        "CFBundleDevelopmentRegion": "zh_CN",
        "CFBundleDisplayName": "房价整理工作台",
        "CFBundleExecutable": "HousePriceTool",
        "CFBundleIconFile": "AppIcon",
        "CFBundleIconName": "AppIcon",
        "CFBundleIdentifier": "local.house-price-tool.workspace",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": "房价整理工作台",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "2.0",
        "CFBundleVersion": "2.0",
        "LSMinimumSystemVersion": "11.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
    }
    with (APP_PATH / "Contents" / "Info.plist").open("wb") as handle:
        plistlib.dump(plist, handle)

    shutil.copytree(ROOT / "src", RESOURCES_DIR / "src", dirs_exist_ok=True)
    shutil.copytree(FRONTEND_DIST, RESOURCES_DIR / "frontend" / "dist", dirs_exist_ok=True)

    python_launcher = """from __future__ import annotations

import runpy
import sys
from pathlib import Path

resources_dir = Path(__file__).resolve().parent
source_dir = resources_dir / "src"
sys.path.insert(0, str(source_dir))
runpy.run_module("house_price_tool.web_main", run_name="__main__")
"""
    _write_text(RESOURCES_DIR / "launcher.py", python_launcher)

    python_bin = sys.executable
    launcher = f"""#!/bin/zsh
set -e
PROJECT_DIR="{ROOT}"
OUTPUT_DIR="$PROJECT_DIR/outputs"
mkdir -p "$OUTPUT_DIR"
PYTHON_CANDIDATES=(
  "$PROJECT_DIR/.venv/bin/python3"
  "$PROJECT_DIR/.venv/bin/python"
  "{python_bin}"
  "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
  "$(command -v python3)"
)
PYTHON_BIN=""
for candidate in "${{PYTHON_CANDIDATES[@]}}"; do
  if [[ -x "$candidate" ]]; then
    PYTHON_BIN="$candidate"
    break
  fi
done
if [[ -z "$PYTHON_BIN" ]]; then
  echo "no usable python found" >> /tmp/house-price-tool-gui.log
  exit 1
fi
echo "launch $(date) project=$PROJECT_DIR python=$PYTHON_BIN" >> /tmp/house-price-tool-gui.log
exec env HOUSE_PRICE_TOOL_OUTPUT_DIR="$OUTPUT_DIR" /usr/bin/arch -arm64 "$PYTHON_BIN" "$PROJECT_DIR/房价整理工作台.app/Contents/Resources/launcher.py" >> /tmp/house-price-tool-gui.log 2>&1
"""
    executable = MACOS_DIR / "HousePriceTool"
    _write_text(executable, launcher)
    os.chmod(executable, 0o755)

    _write_text(APP_PATH / "Contents" / "PkgInfo", "APPL????")
    _make_icon()


if __name__ == "__main__":
    build_app()
