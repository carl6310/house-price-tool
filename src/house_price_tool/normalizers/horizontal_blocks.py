from __future__ import annotations

from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import (
    FormatMismatchError,
    find_building_positions,
    infer_house_type,
    parse_dash_room,
)
from house_price_tool.schema import as_number, as_text, with_sequence


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    building_positions = find_building_positions(data)
    if not building_positions:
        raise FormatMismatchError("未找到楼幢标题")

    records: list[dict[str, Any]] = []
    building_rows = sorted({row for row, _, _ in building_positions})

    for building_row, marker_col, building in building_positions:
        same_row_cols = sorted(col for row, col, _ in building_positions if row == building_row)
        next_cols = [col for col in same_row_cols if col > marker_col]
        block_end_col = next_cols[0] - 1 if next_cols else data.shape[1] - 1
        later_rows = [row for row in building_rows if row > building_row]
        block_end_row = later_rows[0] - 1 if later_rows else data.shape[0] - 1

        row_idx = building_row + 1
        while row_idx <= block_end_row:
            if as_text(data.iat[row_idx, marker_col]) != "房号":
                row_idx += 1
                continue

            unit_type = as_text(data.iat[row_idx, marker_col - 1]) if marker_col > 0 else ""
            area_label = as_text(data.iat[row_idx + 1, marker_col]) if row_idx + 1 <= block_end_row else ""
            price_label = as_text(data.iat[row_idx + 2, marker_col]) if row_idx + 2 <= block_end_row else ""
            total_label = as_text(data.iat[row_idx + 3, marker_col]) if row_idx + 3 <= block_end_row else ""
            if "面" not in area_label or price_label != "单价" or total_label != "总价":
                row_idx += 1
                continue

            for col_idx in range(marker_col + 1, block_end_col + 1):
                parsed_room = parse_dash_room(data.iat[row_idx, col_idx])
                if parsed_room is None:
                    continue
                area = as_number(data.iat[row_idx + 1, col_idx])
                unit_price = as_number(data.iat[row_idx + 2, col_idx])
                total_price = as_number(data.iat[row_idx + 3, col_idx])
                if area is None or unit_price is None or total_price is None:
                    continue

                unit_no, room_no = parsed_room
                records.append({
                    "幢号": building,
                    "单元号": unit_no,
                    "室号": room_no,
                    "房屋类型": infer_house_type(unit_type, default_house_type),
                    "面积": round(area, 2),
                    "单价": round(unit_price, 2),
                    "总价": round(total_price),
                    "户型": unit_type or f"{round(area)}㎡",
                })

            row_idx += 4

    if not records:
        raise FormatMismatchError("未找到横向房号数据块")
    return with_sequence(records)
