from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd


import unicodedata

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = Path(os.environ.get("HOUSE_PRICE_TOOL_OUTPUT_DIR", PROJECT_ROOT / "outputs")).expanduser()
GENERATED_SUFFIXES = ("整理分析后", "整理后")


def base_output_stem(input_path: Path) -> str:
    stem = str(input_path.stem)
    changed = True
    while changed:
        changed = False
        for suffix in GENERATED_SUFFIXES:
            marker = f"_{suffix}"
            if stem.endswith(marker):
                stem = stem[: -len(marker)]
                changed = True
    return stem


def is_generated_output(input_path: Path) -> bool:
    return base_output_stem(input_path) != input_path.stem


def default_output_path(input_path: Path, suffix: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR / f"{base_output_stem(input_path)}_{suffix}{input_path.suffix}"


def remove_default_normalized_output(input_path: Path, keep_path: Path) -> Path | None:
    normalized_path = default_output_path(input_path, "整理后")
    if normalized_path.resolve() == keep_path.resolve() or not normalized_path.exists():
        return None
    normalized_path.unlink()
    return normalized_path


def _display_width(text: str) -> float:
    """Calculate display width for column auto-sizing, treating CJK chars as 2 units."""
    if text is None:
        return 0
    width = 0.0
    for char in str(text):
        if unicodedata.east_asian_width(char) in ("W", "F", "A"):
            width += 1.8  # CJK chars are wider
        else:
            width += 1.0  # ASCII chars
    return width


def _format_dataframe_sheet(writer: pd.ExcelWriter, sheet_name: str) -> None:
    ws = writer.sheets[sheet_name]
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for column_cells in ws.columns:
        max_len = max(_display_width(cell.value) for cell in column_cells)
        # Add padding: 2 for generic, cap min at 10, max at 24
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 10), 24)


def write_dataframe_sheets(path: Path, sheets: Mapping[str, pd.DataFrame]) -> None:
    if not sheets:
        return

    import pandas as pd

    with pd.ExcelWriter(path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
        for sheet_name, data in sheets.items():
            data.to_excel(writer, sheet_name=sheet_name, index=False)
            _format_dataframe_sheet(writer, sheet_name)


def write_dataframe_sheet(path: Path, sheet_name: str, data: pd.DataFrame) -> None:
    write_dataframe_sheets(path, {sheet_name: data})
