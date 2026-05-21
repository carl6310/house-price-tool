from __future__ import annotations

import re
from typing import Any

import pandas as pd

from house_price_tool.normalizers.common import FormatMismatchError, find_building_positions, is_room_no
from house_price_tool.schema import as_number, as_text, with_sequence


def _is_area_header(value: str) -> bool:
    return "面积" in value


def _is_unit_price_header(value: str) -> bool:
    return "单价" in value


def _is_total_price_header(value: str) -> bool:
    return "总价" in value


def _price_group(header: list[str], col_idx: int) -> bool:
    return (
        col_idx + 3 < len(header)
        and _is_area_header(header[col_idx + 1])
        and _is_unit_price_header(header[col_idx + 2])
        and _is_total_price_header(header[col_idx + 3])
    )


def _room_group_starts(header: list[str]) -> list[int]:
    return [
        col_idx
        for col_idx, value in enumerate(header)
        if value in {"房号", "门牌号"} and _price_group(header, col_idx)
    ]


def _area_group_starts(header: list[str]) -> list[int]:
    return [
        col_idx
        for col_idx, value in enumerate(header)
        if col_idx + 2 < len(header)
        and (col_idx == 0 or header[col_idx - 1] not in {"房号", "门牌号"})
        and _is_area_header(value)
        and _is_unit_price_header(header[col_idx + 1])
        and _is_total_price_header(header[col_idx + 2])
    ]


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


def _unit_above(data: pd.DataFrame, header_row: int, group_col: int) -> str:
    for row_idx in range(header_row - 1, max(header_row - 5, -1), -1):
        value = as_text(data.iat[row_idx, group_col])
        if re.fullmatch(r"\d+号", value):
            return value
        for col_idx in range(group_col, -1, -1):
            value = as_text(data.iat[row_idx, col_idx])
            if re.fullmatch(r"\d+号", value):
                return value
    return ""


def _section_before(data: pd.DataFrame, header_row: int) -> str:
    for row_idx in range(header_row - 1, max(header_row - 12, -1), -1):
        row_text = " ".join(as_text(value) for value in data.iloc[row_idx].tolist())
        if "联排" in row_text:
            return "联排"
        if "叠加" in row_text:
            return "叠墅"
    return "住宅"


def _floor_room_no(value: Any) -> int | None:
    match = re.fullmatch(r"(\d+)F", as_text(value))
    if not match:
        return None
    return int(match.group(1)) * 100 + 1


def _append_record(
    records: list[dict[str, Any]],
    *,
    building: str | None,
    unit_no: str,
    room_no: int | None,
    house_type: str,
    area: Any,
    unit_price: Any,
    total_price: Any,
) -> bool:
    parsed_area = as_number(area)
    parsed_unit_price = as_number(unit_price)
    parsed_total_price = as_number(total_price)
    if not building or not unit_no or room_no is None or parsed_area is None or parsed_unit_price is None or parsed_total_price is None:
        return False

    records.append({
        "幢号": building,
        "单元号": unit_no,
        "室号": room_no,
        "房屋类型": house_type,
        "面积": round(parsed_area, 2),
        "单价": round(parsed_unit_price, 2),
        "总价": round(parsed_total_price),
        "户型": f"{round(parsed_area)}㎡",
    })
    return True


def _parse_room_blocks(
    data: pd.DataFrame,
    building_positions: list[tuple[int, int, str]],
    records: list[dict[str, Any]],
    default_house_type: str | None,
) -> None:
    for header_row in range(data.shape[0]):
        header = [as_text(value) for value in data.iloc[header_row].tolist()]
        group_starts = _room_group_starts(header)
        if not group_starts:
            continue

        floor_col = header.index("楼层") if "楼层" in header else None
        for row_idx in range(header_row + 1, data.shape[0]):
            row_has_record = False
            floor_room = _floor_room_no(data.iat[row_idx, floor_col]) if floor_col is not None else None
            for room_col in group_starts:
                building = _latest_building_before(building_positions, header_row, room_col)
                house_type = default_house_type or _section_before(data, header_row)

                if floor_col is None:
                    room_value = data.iat[row_idx, room_col]
                    if not is_room_no(room_value):
                        continue
                    unit_no = _unit_above(data, header_row, room_col)
                    room_no = int(float(room_value))
                else:
                    unit_no = as_text(data.iat[row_idx, room_col])
                    room_no = floor_room

                row_has_record = _append_record(
                    records,
                    building=building,
                    unit_no=unit_no,
                    room_no=room_no,
                    house_type=house_type,
                    area=data.iat[row_idx, room_col + 1],
                    unit_price=data.iat[row_idx, room_col + 2],
                    total_price=data.iat[row_idx, room_col + 3],
                ) or row_has_record

            if not row_has_record and records:
                break


def _parse_area_blocks(
    data: pd.DataFrame,
    building_positions: list[tuple[int, int, str]],
    records: list[dict[str, Any]],
    default_house_type: str | None,
) -> None:
    for header_row in range(data.shape[0]):
        header = [as_text(value) for value in data.iloc[header_row].tolist()]
        group_starts = _area_group_starts(header)
        if not group_starts:
            continue

        for row_idx in range(header_row + 1, data.shape[0]):
            row_has_record = False
            for area_col in group_starts:
                unit_no = _unit_above(data, header_row, area_col)
                building = _latest_building_before(building_positions, header_row, area_col)
                house_type = default_house_type or _section_before(data, header_row)
                row_has_record = _append_record(
                    records,
                    building=building,
                    unit_no=unit_no,
                    room_no=101,
                    house_type=house_type,
                    area=data.iat[row_idx, area_col],
                    unit_price=data.iat[row_idx, area_col + 1],
                    total_price=data.iat[row_idx, area_col + 2],
                ) or row_has_record

            if not row_has_record:
                break


def normalize(data: pd.DataFrame, default_house_type: str | None = None) -> pd.DataFrame:
    building_positions = find_building_positions(data)
    if not building_positions:
        raise FormatMismatchError("未找到楼幢标题")

    records: list[dict[str, Any]] = []
    _parse_room_blocks(data, building_positions, records, default_house_type)
    _parse_area_blocks(data, building_positions, records, default_house_type)

    if not records:
        raise FormatMismatchError("未找到客户意向横向明细")
    return with_sequence(records)
