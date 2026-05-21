from __future__ import annotations

import re
from typing import Any

import pandas as pd


STANDARD_COLUMNS = [
    "序号",
    "幢号",
    "单元号",
    "室号",
    "房屋类型",
    "面积",
    "单价",
    "总价",
    "户型",
]

ANALYZER_REQUIRED_COLUMNS = ["单元号", "室号", "总价", "面积", "幢号", "户型"]


def as_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def as_number(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _text_number(value: Any) -> int:
    match = re.search(r"\d+", as_text(value))
    return int(match.group()) if match else 999999


def sort_standard_rows(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty:
        return data

    result = data.copy()
    room_numbers = pd.to_numeric(result["室号"], errors="coerce")
    result["_building_sort"] = result["幢号"].map(_text_number)
    result["_unit_sort"] = result["单元号"].map(_text_number)
    result["_room_suffix_sort"] = room_numbers.mod(100).fillna(999999)
    result["_floor_sort"] = room_numbers.floordiv(100).fillna(-1)
    result["_room_sort"] = room_numbers.fillna(-1)
    result = result.sort_values(
        by=["_building_sort", "_unit_sort", "_room_suffix_sort", "_floor_sort", "_room_sort"],
        ascending=[True, True, True, False, False],
        kind="mergesort",
    )
    return result.drop(columns=["_building_sort", "_unit_sort", "_room_suffix_sort", "_floor_sort", "_room_sort"])


def with_sequence(records: list[dict[str, Any]]) -> pd.DataFrame:
    data = pd.DataFrame(records)
    if data.empty:
        return pd.DataFrame(columns=STANDARD_COLUMNS)
    data = sort_standard_rows(data)
    data.insert(0, "序号", range(1, len(data) + 1))
    return data[STANDARD_COLUMNS]


def normalize_standard_columns(data: pd.DataFrame) -> pd.DataFrame:
    result = data.copy()
    rename_map = {
        "预测面积": "面积",
        "建筑面积": "面积",
    }
    result = result.rename(columns={k: v for k, v in rename_map.items() if k in result.columns})
    unit_aliases = ["单元号", "门牌号", "门牌", "幢号/门牌号"]
    if "单元号" not in result.columns:
        for alias in unit_aliases[1:]:
            if alias in result.columns:
                result = result.rename(columns={alias: "单元号"})
                break
    result = result.drop(columns=[alias for alias in unit_aliases[1:] if alias in result.columns])

    if "单元号" not in result.columns:
        raise ValueError("标准表缺少字段: ['单元号']")
    if "幢号" not in result.columns:
        result["幢号"] = result["单元号"]
    if "房屋类型" not in result.columns:
        result["房屋类型"] = "公寓"
    if "单价" not in result.columns:
        result["单价"] = pd.NA
    if "序号" not in result.columns:
        result.insert(0, "序号", range(1, len(result) + 1))

    missing = [col for col in ["幢号", "单元号", "室号", "面积", "总价"] if col not in result.columns]
    if missing:
        raise ValueError(f"标准表缺少字段: {missing}")

    if "户型" not in result.columns:
        result["户型"] = pd.NA

    result = result[STANDARD_COLUMNS].copy()
    for column in ["面积", "单价", "总价"]:
        result[column] = pd.to_numeric(result[column], errors="coerce")
    result["室号"] = pd.to_numeric(result["室号"], errors="coerce")
    result = result.dropna(subset=["幢号", "单元号", "室号", "面积", "总价"])
    missing_unit_types = result["户型"].isna() | (result["户型"].astype(str).str.strip() == "")
    if missing_unit_types.any():
        result.loc[missing_unit_types, "户型"] = result.loc[missing_unit_types, "面积"].round().astype(int).astype(str) + "㎡"
    result["室号"] = result["室号"].astype(int)
    result["总价"] = result["总价"].round().astype(int)
    result = sort_standard_rows(result)
    result["序号"] = range(1, len(result) + 1)
    return result[STANDARD_COLUMNS]
