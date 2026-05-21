from __future__ import annotations

from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import FormatMismatchError, find_building_positions, parse_dash_room
from house_price_tool.schema import as_number, as_text, with_sequence


def _latest_building_before(
    building_positions: list[tuple[int, int, str]],
    header_row: int,
    group_col: int,
) -> str | None:
    candidates = [
        (row, col, building)
        for row, col, building in building_positions
        if row < header_row and col <= group_col
    ]
    if not candidates:
        candidates = [(row, col, building) for row, col, building in building_positions if row < header_row]
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[0], item[1]))[2]


def _room_groups(header: list[str]) -> list[int]:
    groups: list[int] = []
    for col_idx, value in enumerate(header):
        if col_idx + 3 >= len(header):
            continue
        has_room_header = value == "房号"
        has_blank_room_header = value == ""
        has_price_group = (
            header[col_idx + 1] in {"面积", "建筑面积", "预测面积"}
            and header[col_idx + 2] == "单价"
            and header[col_idx + 3] == "总价"
        )
        if (has_room_header or has_blank_room_header) and has_price_group:
            groups.append(col_idx)
    return groups


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    building_positions = find_building_positions(data)
    if not building_positions:
        raise FormatMismatchError("未找到楼幢标题")

    records: list[dict[str, Any]] = []

    for header_row in range(data.shape[0]):
        header = [as_text(value) for value in data.iloc[header_row].tolist()]
        if "楼层" not in header:
            continue

        group_starts = _room_groups(header)
        if not group_starts:
            continue

        for row_idx in range(header_row + 1, data.shape[0]):
            row_has_record = False
            for room_col in group_starts:
                building = _latest_building_before(building_positions, header_row, room_col)
                if building is None:
                    continue
                parsed_room = parse_dash_room(data.iat[row_idx, room_col])
                area = as_number(data.iat[row_idx, room_col + 1])
                unit_price = as_number(data.iat[row_idx, room_col + 2])
                total_price = as_number(data.iat[row_idx, room_col + 3])
                if parsed_room is None or area is None or unit_price is None or total_price is None:
                    continue

                unit_no, room_no = parsed_room
                records.append({
                    "幢号": building,
                    "单元号": unit_no,
                    "室号": room_no,
                    "房屋类型": default_house_type or "住宅",
                    "面积": round(area, 2),
                    "单价": round(unit_price, 2),
                    "总价": round(total_price),
                    "户型": f"{round(area)}㎡",
                })
                row_has_record = True

            if not row_has_record and records:
                break

    if not records:
        raise FormatMismatchError("未找到楼层横向房号明细")
    return with_sequence(records)
