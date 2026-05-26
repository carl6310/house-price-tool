"""
数据校验模块 - 文件访问检查与数据逻辑校验
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .config import logger


@dataclass
class ValidationResult:
    """结构化校验结果，供 GUI/CLI 决定后续处理策略。"""

    passed: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    allow_continue: bool = False
    price_mismatches: pd.DataFrame = field(default_factory=pd.DataFrame)


def check_file_access(file_path: Path) -> None:
    """检查文件是否被占用（使用 r+ 模式避免自动创建空文件）"""
    if not file_path.exists():
        return  # 文件不存在时跳过，后续读取时会自然报错
    try:
        with open(file_path, 'r+'):
            pass
    except PermissionError:
        raise PermissionError(f"文件被占用: {file_path}")


def format_validation_message(result: ValidationResult, include_prompt: bool = False) -> str:
    """格式化校验结果，供 GUI/CLI 展示。"""
    if result.passed:
        return "数据逻辑校验通过。"

    message = (
        "检测到数据异常 (含非法字符或逻辑错误):\n\n"
        + "\n".join(result.errors)
    )
    if result.warnings:
        message += "\n\n警告:\n" + "\n".join(result.warnings)
    if include_prompt:
        message += "\n\n建议先修正 Excel 文件。\n是否忽略错误继续处理？"
    return message


def _check_duplicates(data: pd.DataFrame) -> list[str]:
    """检查 幢号+单元号+室号 重复记录"""
    warnings = []
    dup_cols = ['幢号', '单元号', '室号']
    if all(c in data.columns for c in dup_cols):
        duplicates = data[data.duplicated(subset=dup_cols, keep=False)]
        if not duplicates.empty:
            dup_groups = duplicates.groupby(dup_cols).size().reset_index(name='count')
            count = len(dup_groups)
            warnings.append(f"发现 {count} 组重复记录 (幢号+单元号+室号)")
            for _, row in dup_groups.head(3).iterrows():
                warnings.append(
                    f"  - {row['幢号']}幢{row['单元号']}单元{row['室号']}室: "
                    f"重复 {row['count']} 条"
                )
            if count > 3:
                warnings.append("  ... (更多省略)")
    return warnings


def _check_outliers(data: pd.DataFrame) -> list[str]:
    """异常值检测：面积<1 或 价格IQR离群"""
    warnings = []

    # 面积 < 1
    if '面积' in data.columns:
        area = pd.to_numeric(data['面积'], errors='coerce')
        tiny = data[area.notna() & (area < 1)]
        if not tiny.empty:
            warnings.append(f"发现 {len(tiny)} 条面积 < 1 的记录")
            for _, row in tiny.head(3).iterrows():
                building = row.get('幢号', '?')
                unit = row.get('单元号', '?')
                room = row.get('室号', '?')
                warnings.append(f"  - {building}幢{unit}单元{room}室: 面积={row['面积']}")

    # 总价 IQR 离群检测
    if '总价' in data.columns:
        total = pd.to_numeric(data['总价'], errors='coerce').dropna()
        if len(total) >= 4:
            q1 = total.quantile(0.25)
            q3 = total.quantile(0.75)
            iqr = q3 - q1
            lower_bound = q1 - 3.0 * iqr
            upper_bound = q3 + 3.0 * iqr
            outlier_mask = (total < lower_bound) | (total > upper_bound)
            outliers = data.loc[total[outlier_mask].index]
            if not outliers.empty:
                warnings.append(
                    f"发现 {len(outliers)} 条总价离群值 "
                    f"(IQR: {lower_bound:.0f} ~ {upper_bound:.0f})"
                )
                for _, row in outliers.head(3).iterrows():
                    building = row.get('幢号', '?')
                    unit = row.get('单元号', '?')
                    room = row.get('室号', '?')
                    warnings.append(
                        f"  - {building}幢{unit}单元{room}室: 总价={row['总价']}"
                    )

    # 单价 IQR 离群检测
    unit_price_col = None
    for c in data.columns:
        if '单价' in str(c):
            unit_price_col = c
            break

    if unit_price_col and unit_price_col in data.columns:
        up = pd.to_numeric(data[unit_price_col], errors='coerce').dropna()
        if len(up) >= 4:
            q1 = up.quantile(0.25)
            q3 = up.quantile(0.75)
            iqr = q3 - q1
            lower_bound = q1 - 3.0 * iqr
            upper_bound = q3 + 3.0 * iqr
            outlier_mask = (up < lower_bound) | (up > upper_bound)
            outliers = data.loc[up[outlier_mask].index]
            if not outliers.empty:
                warnings.append(
                    f"发现 {len(outliers)} 条单价离群值 "
                    f"(IQR: {lower_bound:.0f} ~ {upper_bound:.0f})"
                )
                for _, row in outliers.head(3).iterrows():
                    building = row.get('幢号', '?')
                    unit = row.get('单元号', '?')
                    room = row.get('室号', '?')
                    warnings.append(
                        f"  - {building}幢{unit}单元{room}室: {unit_price_col}={row[unit_price_col]}"
                    )

    return warnings


def validate_input_data(data: pd.DataFrame) -> ValidationResult:
    """
    验证输入数据的逻辑正确性（含非法字符检查）
    返回结构化结果，不直接与 GUI 交互。
    """
    logger.info("开始数据逻辑校验...")
    errors = []
    warnings = []
    price_mismatches = pd.DataFrame()

    # 定义需要检查的数值列
    numeric_cols = ['面积', '总价']
    unit_price_col: str | None = None
    for c in data.columns:
        if '单价' in str(c):
            unit_price_col = c
            numeric_cols.append(c)
            break

    # 1. 检查非数值字符
    for col in numeric_cols:
        if col in data.columns:
            converted = pd.to_numeric(data[col], errors='coerce')
            invalid_format = data[data[col].notna() & converted.isna()]
            if not invalid_format.empty:
                count = len(invalid_format)
                errors.append(f"发现 {col} 包含非法字符(字母/符号): {count} 条")
                for _, row in invalid_format.head(3).iterrows():
                    building = row.get('幢号', '?')
                    unit = row.get('单元号', '?')
                    room = row.get('室号', '?')
                    errors.append(f"  - 详情: {building}幢{unit}单元{room}室 ({col}='{row[col]}')")
                if count > 3:
                    errors.append("  ... (更多省略)")

    # 2. 检查非正数
    for col in numeric_cols:
        if col in data.columns:
            converted = pd.to_numeric(data[col], errors='coerce')
            non_positive = data[(converted <= 0) & converted.notna()]
            if not non_positive.empty:
                count = len(non_positive)
                errors.append(f"发现 {col} 为 0 或负数: {count} 条")
                for _, row in non_positive.head(3).iterrows():
                    building = row.get('幢号', '?')
                    unit = row.get('单元号', '?')
                    room = row.get('室号', '?')
                    errors.append(f"  - 详情: {building}幢{unit}单元{room}室 ({col}={row[col]})")

    # 3. 检查价格一致性（使用转换后的数值，避免类型问题）
    if unit_price_col and '面积' in data.columns and '总价' in data.columns:
        area = pd.to_numeric(data['面积'], errors='coerce')
        total = pd.to_numeric(data['总价'], errors='coerce')
        unit_p = pd.to_numeric(data[unit_price_col], errors='coerce')

        valid_mask = area.notna() & total.notna() & unit_p.notna() & (total != 0)

        if valid_mask.any():
            cal_total = area[valid_mask] * unit_p[valid_mask]
            diff = (cal_total - total[valid_mask]).abs()

            bad_mask = (diff > 10000) & (diff / total[valid_mask].abs() > 0.01)
            bad_indices = bad_mask[bad_mask].index

            if len(bad_indices) > 0:
                count = len(bad_indices)
                errors.append(f"发现 总价 与 (面积*单价) 不匹配: {count} 条")
                mismatch_rows = []
                for idx in bad_indices[:3]:
                    row = data.loc[idx]
                    building = row.get('幢号', '?')
                    unit_val = row.get('单元号', '?')
                    room = row.get('室号', '?')
                    errors.append(
                        f"  - 详情: {building}幢{unit_val}单元{room}室: "
                        f"标称总价={total[idx]}, 计算={area[idx]}*{unit_p[idx]}={int(cal_total[idx])}"
                    )
                for idx in bad_indices:
                    row = data.loc[idx]
                    calculated_total = round(cal_total[idx])
                    total_diff = calculated_total - total[idx]
                    mismatch_rows.append({
                        "幢号": row.get("幢号"),
                        "单元号": row.get("单元号"),
                        "室号": row.get("室号"),
                        "面积": area[idx],
                        "单价": unit_p[idx],
                        "原总价": total[idx],
                        "计算总价": calculated_total,
                        "差额": total_diff,
                        "差异比例": total_diff / total[idx],
                    })
                price_mismatches = pd.DataFrame(mismatch_rows)

    # 4. 检查重复记录
    warnings.extend(_check_duplicates(data))

    # 5. 异常值检测
    warnings.extend(_check_outliers(data))

    # Log warnings
    for w in warnings:
        logger.warning(w)

    if errors:
        logger.warning("数据校验发现问题")
        for line in errors:
            logger.warning(line)
        return ValidationResult(
            passed=False,
            errors=errors,
            warnings=warnings,
            allow_continue=False,
            price_mismatches=price_mismatches,
        )

    logger.info("数据逻辑校验通过。")
    return ValidationResult(
        passed=True,
        errors=[],
        warnings=warnings,
        allow_continue=True,
        price_mismatches=price_mismatches,
    )
