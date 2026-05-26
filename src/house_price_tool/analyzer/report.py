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

    sheet_failures: list[str] = []

    def record_sheet_failure(sheet_name: str, exc: Exception) -> None:
        logger.exception("生成'%s'工作表失败", sheet_name)
        sheet_failures.append(f"{sheet_name}: {exc}")

    with pd.ExcelWriter(output_path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
        if config.style_name not in writer.book.named_styles:
            writer.book.add_named_style(get_common_style(config.style_name))

        sheet_name = config.output_sheets["all_price_ranges"]
        try:
            process_price_intervals(df, interval).to_excel(writer, sheet_name=sheet_name, index=False)
            ws_all_ranges = writer.sheets[sheet_name]
            apply_worksheet_format(ws_all_ranges, config.style_name)
            ws_all_ranges.sheet_state = "hidden"
        except Exception as exc:
            record_sheet_failure(sheet_name, exc)

        sheet_name = config.output_sheets["price_area_dist"]
        try:
            df_area = create_price_area_table(df, interval)
            df_area.to_excel(writer, sheet_name=sheet_name, index=True)
            ws_area = writer.sheets[sheet_name]
            for row in ws_area.iter_rows():
                ws_area.row_dimensions[row[0].row].height = 50
                for cell in row:
                    cell.style = config.style_name
            for idx in range(1, ws_area.max_column + 1):
                ws_area.column_dimensions[get_column_letter(idx)].width = 20
        except Exception as exc:
            record_sheet_failure(sheet_name, exc)

        sheet_name = config.output_sheets["price_detail"]
        try:
            create_price_detail_table(df).to_excel(writer, sheet_name=sheet_name, index=False, header=False)
            style_detail_table(writer.sheets[sheet_name])
        except Exception as exc:
            record_sheet_failure(sheet_name, exc)

        sheet_name = config.output_sheets["unit_type_stats"]
        try:
            create_unit_type_stats(df).to_excel(writer, sheet_name=sheet_name, index=False)
            ws_stats = writer.sheets[sheet_name]
            apply_worksheet_format(ws_stats, config.style_name)
            num_cols = ws_stats.max_column
            for col_idx in range(1, num_cols + 1):
                ws_stats.column_dimensions[get_column_letter(col_idx)].width = 18
        except Exception as exc:
            record_sheet_failure(sheet_name, exc)

        sheet_name = config.output_sheets["price_check"]
        try:
            if validation.price_mismatches.empty:
                if sheet_name in writer.book.sheetnames:
                    writer.book.remove(writer.book[sheet_name])
            else:
                validation.price_mismatches.to_excel(writer, sheet_name=sheet_name, index=False)
                ws_price_check = writer.sheets[sheet_name]
                apply_worksheet_format(ws_price_check, config.style_name)
                for col in range(1, ws_price_check.max_column + 1):
                    ws_price_check.column_dimensions[get_column_letter(col)].width = 16
                # Apply percentage format to the last column (差异比例)
                num_cols = ws_price_check.max_column
                pct_col_letter = get_column_letter(num_cols)
                for cell in ws_price_check[pct_col_letter][1:]:
                    cell.number_format = "0.00%"
        except Exception as exc:
            record_sheet_failure(sheet_name, exc)

        sheet_name = config.output_sheets["price_distribution"]
        try:
            df_dist = process_price_distribution(df)
            if not df_dist.empty:
                df_dist.to_excel(
                    writer,
                    sheet_name=sheet_name,
                    index=False, header=False,
                )
                if sheet_name in writer.sheets:
                    style_dist_table(writer.sheets[sheet_name])
        except Exception as exc:
            record_sheet_failure(sheet_name, exc)

    if sheet_failures:
        raise RuntimeError("分析报表生成失败: " + "；".join(sheet_failures))

    result = collect_summary_stats(df)
    # Return validation warnings to caller
    result['validation_warnings'] = validation.warnings
    result['validation_errors'] = validation.errors
    return result
