"""
Excel 格式化模块 - 样式定义与应用
"""
import math

from openpyxl.styles import Font, Alignment, NamedStyle, PatternFill, Border, Side
from openpyxl.utils import get_column_letter


def get_common_style(style_name: str) -> NamedStyle:
    """获取通用Excel样式"""
    style = NamedStyle(name=style_name)
    style.font = Font(name='微软雅黑', size=11)
    style.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    return style


def apply_worksheet_format(worksheet, style_name: str) -> None:
    """应用基础行列格式"""
    for row in worksheet.iter_rows():
        worksheet.row_dimensions[row[0].row].height = 25
        for cell in row:
            cell.style = style_name
    for col in worksheet.columns:
        column_letter = get_column_letter(col[0].column)
        worksheet.column_dimensions[column_letter].width = 15


def _has_value(value) -> bool:
    """Shared null/empty check for cell values."""
    if value is None:
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    value_str = str(value).strip()
    return value_str not in {"", "nan", "None"}


def style_detail_table(worksheet) -> None:
    """设置详细价格表样式"""
    thin = Side(style='thin', color='000000')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    grey = PatternFill(start_color='E0E0E0', end_color='E0E0E0', fill_type='solid')
    align = Alignment(horizontal='center', vertical='center', wrap_text=True)
    header_f = Font(name='微软雅黑', size=12, bold=True)
    normal_f = Font(name='微软雅黑', size=11)
    cols_per_room = 6

    def get_block_end_col(room_row: int) -> int:
        """根据室号标题行推导当前单元块宽（按 6 列一组）"""
        if room_row > worksheet.max_row:
            return max_col

        last_room_start = 0
        for col in range(1, max_col + 1, cols_per_room):
            if _has_value(worksheet.cell(row=room_row, column=col).value):
                last_room_start = col

        if last_room_start == 0:
            return max_col
        return min(last_room_start + cols_per_room - 1, max_col)

    max_col = worksheet.max_column
    for col in range(1, max_col + 1):
        worksheet.column_dimensions[get_column_letter(col)].width = 15

    # 预先记录每个"幢/单元"标题行应该合并到的终止列，避免按全表最大列数粗暴合并
    title_row_end_col = {}
    for row_idx in range(1, worksheet.max_row + 1):
        first_val = worksheet.cell(row=row_idx, column=1).value
        first_str = str(first_val) if _has_value(first_val) else ""
        if "单元" in first_str and "总价" not in first_str:
            block_end_col = get_block_end_col(row_idx + 1)
            title_row_end_col[row_idx] = block_end_col

            if row_idx > 1:
                prev_val = worksheet.cell(row=row_idx - 1, column=1).value
                prev_str = str(prev_val) if _has_value(prev_val) else ""
                if "幢" in prev_str and "总价" not in prev_str:
                    title_row_end_col[row_idx - 1] = block_end_col

    for row in worksheet.iter_rows():
        if all(not _has_value(c.value) for c in row):
            worksheet.row_dimensions[row[0].row].height = 20
            continue

        worksheet.row_dimensions[row[0].row].height = 20
        first_val = str(row[0].value).strip() if _has_value(row[0].value) else ""

        if ("幢" in first_val or "单元" in first_val) and ("总价" not in first_val):
            cell = row[0]
            cell.font, cell.alignment, cell.border = header_f, align, border
            if "幢" in first_val:
                cell.fill = grey
            end_col = title_row_end_col.get(cell.row, max_col)
            worksheet.merge_cells(
                start_row=cell.row, start_column=1,
                end_row=cell.row, end_column=end_col
            )
        elif "整列均价" in first_val or ("室" in first_val and "号" not in first_val):
            for i in range(0, max_col, cols_per_room):
                if i < len(row) and _has_value(row[i].value):
                    cell = row[i]
                    cell.alignment, cell.border = align, border
                    cell.font = header_f
                    if "整列均价" not in str(cell.value):
                        cell.fill = grey
                    worksheet.merge_cells(
                        start_row=cell.row, start_column=cell.column,
                        end_row=cell.row, end_column=cell.column + cols_per_room - 1
                    )
        else:
            for cell in row:
                if _has_value(cell.value):
                    cell.border, cell.alignment, cell.font = border, align, normal_f


def style_dist_table(worksheet) -> None:
    """设置房价分布表样式（bold_keywords 已提至循环外）"""
    thin = Side(style='thin', color='000000')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    align = Alignment(horizontal='center', vertical='center', wrap_text=True)
    bold_f = Font(name='微软雅黑', size=11, bold=True)
    norm_f = Font(name='微软雅黑', size=11)
    bold_keywords = {"幢", "单元", "室", "房号", "最高价", "最低价", "均价"}

    worksheet.column_dimensions['A'].width = 10
    for col in range(2, worksheet.max_column + 1):
        worksheet.column_dimensions[get_column_letter(col)].width = 12

    for row in worksheet.iter_rows():
        if all(not _has_value(c.value) for c in row):
            worksheet.row_dimensions[row[0].row].height = 15
            continue

        worksheet.row_dimensions[row[0].row].height = 20
        for cell in row:
            if _has_value(cell.value):
                cell.alignment, cell.border = align, border
                val = str(cell.value)
                if any(x in val for x in bold_keywords):
                    cell.font = bold_f
                else:
                    cell.font = norm_f
