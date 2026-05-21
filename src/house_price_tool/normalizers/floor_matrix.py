from __future__ import annotations

from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import FormatMismatchError, find_building_positions, is_building_label, is_room_no
from house_price_tool.schema import as_number, as_text, with_sequence


def _latest_building_before(
    building_positions: list[tuple[int, int, str]],
    header_row: int,
    section_col: int,
) -> str | None:
    candidates = [
        (row, col, building)
        for row, col, building in building_positions
        if row < header_row and col <= section_col
    ]
    if not candidates:
        candidates = [(row, col, building) for row, col, building in building_positions if row < header_row]
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[0], item[1]))[2]


def _find_next_header_or_building_row(data: pd.DataFrame, start_row: int) -> int:
    for row_idx in range(start_row + 1, data.shape[0]):
        row_values = [as_text(value) for value in data.iloc[row_idx].tolist()]
        if "层次(实际)" in row_values or any(is_building_label(value) for value in row_values):
            return row_idx
    return data.shape[0]


def _section_door_no(data: pd.DataFrame, header_row: int, section_col: int, next_section_col: int) -> str:
    for col_idx in range(section_col, next_section_col):
        value = as_text(data.iat[header_row - 1, col_idx]) if header_row > 0 else ""
        if value.endswith("号") and value[:-1].isdigit():
            return value
    return ""


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    building_positions = find_building_positions(data)
    if not building_positions:
        raise FormatMismatchError("未找到楼幢标题")

    records: list[dict[str, Any]] = []

    for header_row in range(data.shape[0]):
        header_values = [as_text(value) for value in data.iloc[header_row].tolist()]
        if "层次(实际)" not in header_values:
            continue

        section_cols = [col_idx for col_idx, value in enumerate(header_values) if value == "层次(实际)"]
        section_cols.append(data.shape[1])
        data_end_row = _find_next_header_or_building_row(data, header_row)

        for section_idx in range(len(section_cols) - 1):
            section_col = section_cols[section_idx]
            next_section_col = section_cols[section_idx + 1]
            building = _latest_building_before(building_positions, header_row, section_col)
            if building is None:
                continue

            unit_no = _section_door_no(data, header_row, section_col, next_section_col)
            room_group_cols = [
                col_idx
                for col_idx in range(section_col + 1, next_section_col)
                if as_text(data.iat[header_row, col_idx]) == "室号"
            ]

            for row_idx in range(header_row + 1, data_end_row):
                floor_label = as_text(data.iat[row_idx, section_col])
                if not floor_label.endswith("F"):
                    continue

                for room_col in room_group_cols:
                    room_no = data.iat[row_idx, room_col]
                    area = as_number(data.iat[row_idx, room_col + 1]) if room_col + 1 < data.shape[1] else None
                    unit_price = as_number(data.iat[row_idx, room_col + 2]) if room_col + 2 < data.shape[1] else None
                    total_price = as_number(data.iat[row_idx, room_col + 3]) if room_col + 3 < data.shape[1] else None
                    if not is_room_no(room_no) or area is None or unit_price is None or total_price is None:
                        continue

                    records.append({
                        "幢号": building,
                        "单元号": unit_no,
                        "室号": int(float(room_no)),
                        "房屋类型": default_house_type or "公寓",
                        "面积": round(area, 2),
                        "单价": round(unit_price, 2),
                        "总价": round(total_price),
                        "户型": f"{round(area)}㎡",
                    })

    if not records:
        raise FormatMismatchError("未找到楼层矩阵明细")
    return with_sequence(records)
