from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = Path(os.environ.get("HOUSE_PRICE_TOOL_OUTPUT_DIR", PROJECT_ROOT / "outputs")).expanduser()


def default_output_path(input_path: Path, suffix: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR / f"{input_path.stem}_{suffix}{input_path.suffix}"


def remove_default_normalized_output(input_path: Path, keep_path: Path) -> Path | None:
    normalized_path = default_output_path(input_path, "整理后")
    if normalized_path.resolve() == keep_path.resolve() or not normalized_path.exists():
        return None
    normalized_path.unlink()
    return normalized_path


def _format_dataframe_sheet(writer: pd.ExcelWriter, sheet_name: str) -> None:
    ws = writer.sheets[sheet_name]
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for column_cells in ws.columns:
        max_len = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column_cells)
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 10), 20)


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
