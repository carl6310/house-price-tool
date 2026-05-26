from __future__ import annotations

import re
from typing import Any

import pandas as pd

from house_price_tool.schema import as_number, as_text


class FormatMismatchError(ValueError):
    """Raised when a parser determines the sheet is not its target format.

    Distinguished from plain ValueError which indicates the format was
    recognised but data parsing failed."""


def is_building_label(value: Any) -> bool:
    return bool(re.fullmatch(r"\d+(幢|#)(?:[（(].*?[）)])?", as_text(value)))


def is_room_no(value: Any) -> bool:
    number = as_number(value)
    return number is not None and float(number).is_integer() and number > 0


def find_building_positions(data: pd.DataFrame) -> list[tuple[int, int, str]]:
    positions: list[tuple[int, int, str]] = []
    for row_idx in range(data.shape[0]):
        for col_idx in range(data.shape[1]):
            value = data.iat[row_idx, col_idx]
            if is_building_label(value):
                match = re.match(r"(\d+)(?:幢|#)", as_text(value))
                if match:
                    positions.append((row_idx, col_idx, f"{match.group(1)}幢"))
    return positions


def parse_dash_room(value: Any) -> tuple[str, int] | None:
    match = re.fullmatch(r"(\d+)\D+(\d+)", as_text(value))
    if not match:
        return None
    return f"{match.group(1)}号", int(match.group(2))


def infer_house_type(unit_type: str, default_house_type: str | None) -> str:
    if default_house_type:
        return default_house_type
    if "叠" in unit_type:
        return "叠墅"
    return "住宅"


def latest_building_before(
    building_positions: list[tuple[int, int, str]],
    header_row: int,
    ref_col: int,
) -> str | None:
    """Return the building label closest to *ref_col* that appears before *header_row*."""
    candidates = [
        (row, col, building)
        for row, col, building in building_positions
        if row < header_row and col <= ref_col
    ]
    if not candidates:
        candidates = [(row, col, building) for row, col, building in building_positions if row < header_row]
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[0], item[1]))[2]
