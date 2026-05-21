from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.utils import get_column_letter

from house_price_tool.analyzer.config import AppConfig, logger
from house_price_tool.analyzer.formatter import (
    apply_worksheet_format,
    get_common_style,
    style_detail_table,
    style_dist_table,
)
from house_price_tool.analyzer.processor import (
    collect_summary_stats,
    create_price_area_table,
    create_price_detail_table,
    create_unit_type_stats,
    preprocess_data,
    process_price_distribution,
    process_price_intervals,
)
from house_price_tool.analyzer.validator import validate_input_data
from house_price_tool.schema import normalize_standard_columns


def analyze_sheet(
    input_path: Path,
    source_sheet: str,
    output_path: Path,
    interval_wan: int,
    config: AppConfig | None = None,
) -> dict:
    config = config or AppConfig()
    raw = pd.read_excel(input_path, sheet_name=source_sheet)
    standard = normalize_standard_columns(raw)

    validation = validate_input_data(standard)
    if not validation.passed:
        for err in validation.errors:
            logger.warning(err)

    df = preprocess_data(standard, config)
    interval = interval_wan * 10000

    if input_path.resolve() != output_path.resolve():
        output_path.write_bytes(input_path.read_bytes())

    with pd.ExcelWriter(output_path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
        if config.style_name not in writer.book.named_styles:
            writer.book.add_named_style(get_common_style(config.style_name))

        process_price_intervals(df, interval).to_excel(
            writer, sheet_name=config.output_sheets["all_price_ranges"], index=False
        )
        ws_all_ranges = writer.sheets[config.output_sheets["all_price_ranges"]]
        apply_worksheet_format(ws_all_ranges, config.style_name)
        ws_all_ranges.sheet_state = "hidden"

        df_area = create_price_area_table(df, interval)
        df_area.to_excel(writer, sheet_name=config.output_sheets["price_area_dist"], index=True)
        ws_area = writer.sheets[config.output_sheets["price_area_dist"]]
        for row in ws_area.iter_rows():
            ws_area.row_dimensions[row[0].row].height = 50
            for cell in row:
                cell.style = config.style_name
        for idx in range(1, ws_area.max_column + 1):
            ws_area.column_dimensions[get_column_letter(idx)].width = 20

        create_price_detail_table(df).to_excel(
            writer, sheet_name=config.output_sheets["price_detail"], index=False, header=False
        )
        style_detail_table(writer.sheets[config.output_sheets["price_detail"]])

        create_unit_type_stats(df).to_excel(
            writer, sheet_name=config.output_sheets["unit_type_stats"], index=False
        )
        ws_stats = writer.sheets[config.output_sheets["unit_type_stats"]]
        apply_worksheet_format(ws_stats, config.style_name)
        for col in ["A", "B", "C", "D", "E", "F"]:
            ws_stats.column_dimensions[col].width = 18

        price_check_sheet = config.output_sheets["price_check"]
        if validation.price_mismatches.empty:
            if price_check_sheet in writer.book.sheetnames:
                writer.book.remove(writer.book[price_check_sheet])
        else:
            validation.price_mismatches.to_excel(writer, sheet_name=price_check_sheet, index=False)
            ws_price_check = writer.sheets[price_check_sheet]
            apply_worksheet_format(ws_price_check, config.style_name)
            for col in range(1, ws_price_check.max_column + 1):
                ws_price_check.column_dimensions[get_column_letter(col)].width = 16
            for cell in ws_price_check["I"][1:]:
                cell.number_format = "0.00%"

        process_price_distribution(df, writer, config.output_sheets["price_distribution"])
        if config.output_sheets["price_distribution"] in writer.sheets:
            style_dist_table(writer.sheets[config.output_sheets["price_distribution"]])

    return collect_summary_stats(df)
