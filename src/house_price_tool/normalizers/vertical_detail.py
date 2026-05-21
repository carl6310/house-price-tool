from __future__ import annotations

import re
from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import FormatMismatchError, parse_dash_room
from house_price_tool.schema import as_number, as_text, with_sequence


def _building_from_title(data: pd.DataFrame, header_row: int) -> str:
    for row_idx in range(header_row - 1, max(header_row - 8, -1), -1):
        for value in data.iloc[row_idx].tolist():
            text = as_text(value)
            match = re.match(r"(\d+)\s*#", text)
            if match:
                return f"{match.group(1)}幢"
    return ""


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    records: list[dict[str, Any]] = []

    for header_row in range(data.shape[0]):
        header = [as_text(value) for value in data.iloc[header_row].tolist()]
        required = {"房号", "户型", "预测面积", "单价", "总价"}
        if not required.issubset(set(header)):
            continue

        col = {name: header.index(name) for name in required}
        building = _building_from_title(data, header_row)
        row_idx = header_row + 1
        while row_idx < data.shape[0]:
            room_text = as_text(data.iat[row_idx, col["房号"]])
            if room_text in {"", "合计/均价"}:
                break

            parsed_room = parse_dash_room(room_text)
            area = as_number(data.iat[row_idx, col["预测面积"]])
            unit_price = as_number(data.iat[row_idx, col["单价"]])
            total_price = as_number(data.iat[row_idx, col["总价"]])
            unit_type = as_text(data.iat[row_idx, col["户型"]])
            if parsed_room and area is not None and unit_price is not None and total_price is not None:
                unit_no, room_no = parsed_room
                records.append({
                    "幢号": building or unit_no.replace("号", "幢"),
                    "单元号": unit_no,
                    "室号": room_no,
                    "房屋类型": default_house_type or "公寓",
                    "面积": round(area, 2),
                    "单价": round(unit_price, 2),
                    "总价": round(total_price),
                    "户型": unit_type or f"{round(area)}㎡",
                })
            row_idx += 1

    if not records:
        raise FormatMismatchError("未找到竖向明细块")
    return with_sequence(records)
