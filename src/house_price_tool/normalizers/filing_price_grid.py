from __future__ import annotations

import re
from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import FormatMismatchError
from house_price_tool.schema import as_number, as_text, with_sequence


def _building_from_title(data: pd.DataFrame, header_row: int) -> str | None:
    for row_idx in range(header_row - 1, max(header_row - 5, -1), -1):
        for value in data.iloc[row_idx].tolist():
            text = as_text(value)
            match = re.search(r"(\d+)\s*幢", text)
            if match:
                return f"{match.group(1)}幢"
    return None


def _room_groups(header: list[str]) -> list[int]:
    groups: list[int] = []
    for col_idx, value in enumerate(header):
        if value != "房号" or col_idx + 3 >= len(header):
            continue
        area_header = header[col_idx + 1]
        unit_price_header = header[col_idx + 2]
        total_header = header[col_idx + 3]
        if "面积" in area_header and "单价" in unit_price_header and ("备案价" in total_header or "总价" in total_header):
            groups.append(col_idx)
    return groups


def _parse_room_code(value: Any) -> tuple[str, int] | None:
    text = as_text(value)
    match = re.fullmatch(r"(?:[A-Za-z]\d+-)?(\d+)-(\d+)", text)
    if not match:
        return None
    return f"{match.group(1)}号", int(match.group(2))


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    records: list[dict[str, Any]] = []

    for header_row in range(data.shape[0]):
        header = [as_text(value) for value in data.iloc[header_row].tolist()]
        group_starts = _room_groups(header)
        if not group_starts:
            continue

        building = _building_from_title(data, header_row)
        if building is None:
            continue

        for row_idx in range(header_row + 1, data.shape[0]):
            row_has_record = False
            for room_col in group_starts:
                parsed_room = _parse_room_code(data.iat[row_idx, room_col])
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
        raise FormatMismatchError("未找到备案价横向房号明细")
    return with_sequence(records)
