from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from house_price_tool.normalizers import (
    actual_floor_matrix,
    customer_intent_grid,
    filing_price_grid,
    floor_matrix,
    floor_room_grid,
    horizontal_blocks,
    vertical_detail,
)
from house_price_tool.normalizers.common import FormatMismatchError
from house_price_tool.schema import STANDARD_COLUMNS, as_number, as_text, normalize_standard_columns
from house_price_tool.workbook import write_dataframe_sheets

NORMALIZED_SHEET_SUFFIX = "_整理后"


@dataclass
class NormalizeResult:
    source_sheet: str
    output_sheet: str
    rows: int
    parser: str


@dataclass
class SkipResult:
    source_sheet: str
    reason: str


def _is_standard_header(data: pd.DataFrame) -> bool:
    if data.empty:
        return False
    first_row = [str(value).strip() for value in data.iloc[0].tolist() if pd.notna(value)]
    required = {"室号", "总价"}
    unit_aliases = {"单元号", "门牌号", "门牌", "幢号/门牌号"}
    area_aliases = {"面积", "建筑面积", "预测面积"}
    headers = set(first_row)
    return required.issubset(headers) and bool(unit_aliases.intersection(headers)) and bool(area_aliases.intersection(headers))


def _safe_sheet_name(name: str) -> str:
    cleaned = "".join(ch for ch in name if ch not in r"[]:*?/\\")
    while cleaned.endswith(NORMALIZED_SHEET_SUFFIX):
        cleaned = cleaned[: -len(NORMALIZED_SHEET_SUFFIX)]
    return f"{cleaned[:24]}{NORMALIZED_SHEET_SUFFIX}"


def _house_key(row: pd.Series) -> tuple[str, str, int] | None:
    room_no = as_number(row.get("室号"))
    if room_no is None:
        return None
    return as_text(row.get("幢号")), as_text(row.get("单元号")), int(room_no)


def _load_house_type_overrides(path: Path, sheet_name: str) -> dict[tuple[str, str, int], object]:
    if not path.exists():
        return {}
    try:
        existing = pd.read_excel(path, sheet_name=sheet_name)
    except Exception:
        return {}
    try:
        existing = normalize_standard_columns(existing)
    except ValueError:
        return {}

    overrides: dict[tuple[str, str, int], object] = {}
    for _, row in existing.iterrows():
        key = _house_key(row)
        house_type = row.get("户型")
        if key is not None and pd.notna(house_type) and as_text(house_type):
            overrides[key] = house_type
    return overrides


def _remove_stale_chained_sheets(path: Path, output_sheets: set[str]) -> list[str]:
    if not path.exists() or not output_sheets:
        return []

    from openpyxl import load_workbook

    workbook = load_workbook(path)
    removed: list[str] = []
    try:
        for sheet_name in list(workbook.sheetnames):
            if sheet_name in output_sheets:
                continue
            if NORMALIZED_SHEET_SUFFIX not in sheet_name:
                continue
            if _safe_sheet_name(sheet_name) in output_sheets:
                workbook.remove(workbook[sheet_name])
                removed.append(sheet_name)
        if removed:
            workbook.save(path)
    finally:
        workbook.close()
    return removed


def _apply_house_type_overrides(
    normalized: pd.DataFrame,
    overrides: dict[tuple[str, str, int], object],
) -> pd.DataFrame:
    if not overrides:
        return normalized

    result = normalized.copy()
    for idx, row in result.iterrows():
        key = _house_key(row)
        if key in overrides:
            result.at[idx, "户型"] = overrides[key]
    return result


PARSERS = [
    ("standard", None),
    ("floor_matrix", floor_matrix.normalize),
    ("floor_room_grid", floor_room_grid.normalize),
    ("actual_floor_matrix", actual_floor_matrix.normalize),
    ("customer_intent_grid", customer_intent_grid.normalize),
    ("filing_price_grid", filing_price_grid.normalize),
    ("horizontal_blocks", horizontal_blocks.normalize),
    ("vertical_detail", vertical_detail.normalize),
]


def normalize_dataframe(data: pd.DataFrame, default_house_type: str | None = None) -> tuple[str, pd.DataFrame]:
    if _is_standard_header(data):
        data.columns = data.iloc[0].tolist()
        return "standard", normalize_standard_columns(data.iloc[1:].reset_index(drop=True))

    errors: list[str] = []
    for parser_name, parser in PARSERS[1:]:
        try:
            return parser_name, parser(data, default_house_type=default_house_type)
        except FormatMismatchError as exc:
            errors.append(f"{parser_name}: {exc}")

    raise ValueError("; ".join(errors))


def normalize_workbook(
    input_path: Path,
    output_path: Path,
    source_sheet: str | None = None,
    all_sheets: bool = False,
    default_house_type: str | None = None,
) -> tuple[list[NormalizeResult], list[SkipResult]]:
    excel = pd.ExcelFile(input_path)
    sheet_names = excel.sheet_names if all_sheets else [source_sheet or excel.sheet_names[0]]
    existing_house_types = {
        _safe_sheet_name(sheet_name): _load_house_type_overrides(output_path, _safe_sheet_name(sheet_name))
        for sheet_name in sheet_names
    }

    if input_path.resolve() != output_path.resolve():
        output_path.write_bytes(input_path.read_bytes())

    converted: list[NormalizeResult] = []
    skipped: list[SkipResult] = []
    sheets_to_write: dict[str, pd.DataFrame] = {}

    for sheet_name in sheet_names:
        raw = pd.read_excel(excel, sheet_name=sheet_name, header=None)
        if raw.empty:
            skipped.append(SkipResult(sheet_name, "空工作表"))
            continue
        try:
            parser_name, normalized = normalize_dataframe(raw, default_house_type=default_house_type)
        except ValueError as exc:
            skipped.append(SkipResult(sheet_name, str(exc)))
            continue

        output_sheet = _safe_sheet_name(sheet_name)
        if output_sheet in sheets_to_write:
            skipped.append(SkipResult(sheet_name, f"与已整理工作表 {output_sheet} 重名，已跳过重复来源"))
            continue
        normalized = _apply_house_type_overrides(normalized, existing_house_types.get(output_sheet, {}))
        sheets_to_write[output_sheet] = normalized[STANDARD_COLUMNS]
        converted.append(NormalizeResult(sheet_name, output_sheet, len(normalized), parser_name))

    for sheet_name in _remove_stale_chained_sheets(output_path, set(sheets_to_write)):
        skipped.append(SkipResult(sheet_name, "已清理历史重复整理表"))

    write_dataframe_sheets(output_path, sheets_to_write)
    return converted, skipped
