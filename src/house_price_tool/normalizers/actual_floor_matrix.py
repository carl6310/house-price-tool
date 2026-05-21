from __future__ import annotations

from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import FormatMismatchError, find_building_positions, is_room_no
from house_price_tool.schema import as_number, as_text, with_sequence


def _room_groups(header: list[str]) -> list[int]:
    groups: list[int] = []
    for col_idx, value in enumerate(header):
        if value != "室号" or col_idx + 3 >= len(header):
            continue
        if header[col_idx + 1] in {"建筑面积", "面积", "预测面积"} and header[col_idx + 2] == "单价" and header[col_idx + 3] == "总价":
            groups.append(col_idx)
    return groups


def _latest_building(building_positions: list[tuple[int, int, str]], header_row: int) -> str | None:
    candidates = [(row, col, building) for row, col, building in building_positions if row < header_row]
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[0], item[1]))[2]


def _unit_before_group(data: pd.DataFrame, header_row: int, group_col: int) -> str:
    for row_idx in range(header_row - 1, max(header_row - 5, -1), -1):
        for col_idx in range(group_col, -1, -1):
            value = as_text(data.iat[row_idx, col_idx])
            if value.endswith("号") and value[:-1].isdigit():
                return value
    return ""


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    building_positions = find_building_positions(data)
    if not building_positions:
        raise FormatMismatchError("未找到楼幢标题")

    records: list[dict[str, Any]] = []

    for header_row in range(data.shape[0]):
        header = [as_text(value) for value in data.iloc[header_row].tolist()]
        group_starts = _room_groups(header)
        if not group_starts:
            continue

        building = _latest_building(building_positions, header_row)
        if building is None:
            continue

        floor_col = 0
        for row_idx in range(header_row + 1, data.shape[0]):
            floor_label = as_text(data.iat[row_idx, floor_col])
            if not floor_label.endswith("F"):
                if records:
                    break
                continue

            for room_col in group_starts:
                room_no = data.iat[row_idx, room_col]
                area = as_number(data.iat[row_idx, room_col + 1])
                unit_price = as_number(data.iat[row_idx, room_col + 2])
                total_price = as_number(data.iat[row_idx, room_col + 3])
                if not is_room_no(room_no) or area is None or unit_price is None or total_price is None:
                    continue

                records.append({
                    "幢号": building,
                    "单元号": _unit_before_group(data, header_row, room_col),
                    "室号": int(float(room_no)),
                    "房屋类型": default_house_type or "住宅",
                    "面积": round(area, 2),
                    "单价": round(unit_price, 2),
                    "总价": round(total_price),
                    "户型": f"{round(area)}㎡",
                })

    if not records:
        raise FormatMismatchError("未找到实际楼层矩阵明细")
    return with_sequence(records)
