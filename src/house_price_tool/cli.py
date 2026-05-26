from __future__ import annotations

import argparse
import sys
from pathlib import Path

from house_price_tool import __version__
from house_price_tool.analyzer.report import analyze_sheet
from house_price_tool.normalizers.registry import normalize_workbook
from house_price_tool.workbook import default_output_path, remove_default_normalized_output


def _print_normalize_report(converted, skipped) -> None:
    if converted:
        print("已整理:")
        for item in converted:
            print(f"  {item.source_sheet} -> {item.output_sheet}: {item.rows} 套 ({item.parser})")
    if skipped:
        print("已跳过:")
        for item in skipped:
            print(f"  {item.source_sheet}: {item.reason}")


def _check_input_file(file_path: str) -> Path:
    """Validate input file exists and return as Path."""
    p = Path(file_path).expanduser()
    if not p.exists():
        print(f"错误: 输入文件不存在: {p}", file=sys.stderr)
        sys.exit(1)
    if not p.is_file():
        print(f"错误: 路径不是文件: {p}", file=sys.stderr)
        sys.exit(1)
    return p


def cmd_normalize(args: argparse.Namespace) -> None:
    input_path = _check_input_file(args.file)
    output_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, "整理后")
    try:
        converted, skipped = normalize_workbook(
            input_path=input_path,
            output_path=output_path,
            source_sheet=args.sheet,
            all_sheets=args.all,
            default_house_type=args.house_type,
        )
        print(f"输出: {output_path}")
        _print_normalize_report(converted, skipped)
    except Exception as e:
        print(f"整理失败: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_analyze(args: argparse.Namespace) -> None:
    input_path = _check_input_file(args.file)
    output_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, "分析后")
    try:
        summary = analyze_sheet(input_path, args.sheet, output_path, args.interval)
        print(f"输出: {output_path}")
        print(f"套数: {summary['total_units']}, 楼幢: {summary['buildings']}, 户型: {summary['unit_types']}")
        if summary.get('validation_warnings'):
            print("数据警告:")
            for w in summary['validation_warnings']:
                print(f"  {w}")
    except Exception as e:
        print(f"分析失败: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_run(args: argparse.Namespace) -> None:
    input_path = _check_input_file(args.file)
    final_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, "整理分析后")
    normalized_path = Path(args.normalized_output).expanduser() if args.normalized_output else final_path
    try:
        converted, skipped = normalize_workbook(
            input_path=input_path,
            output_path=normalized_path,
            source_sheet=args.sheet,
            all_sheets=args.all,
            default_house_type=args.house_type,
        )
        _print_normalize_report(converted, skipped)
        if not converted:
            print("错误: 没有可分析的整理结果。", file=sys.stderr)
            sys.exit(1)

        target_sheet = args.analyze_sheet or converted[0].output_sheet
        summary = analyze_sheet(normalized_path, target_sheet, final_path, args.interval)
        removed_path = None
        if args.normalized_output is None:
            removed_path = remove_default_normalized_output(input_path, final_path)
        if normalized_path == final_path:
            print(f"输出: {final_path}")
        else:
            print(f"整理输出: {normalized_path}")
            print(f"分析输出: {final_path}")
        if removed_path:
            print(f"已清理中间文件: {removed_path}")
        print(f"分析工作表: {target_sheet}")
        print(f"套数: {summary['total_units']}, 楼幢: {summary['buildings']}, 户型: {summary['unit_types']}")
        if summary.get('validation_warnings'):
            print("数据警告:")
            for w in summary['validation_warnings']:
                print(f"  {w}")
    except Exception as e:
        print(f"处理失败: {e}", file=sys.stderr)
        sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="房价表整理与分析工具 - 支持多种格式Excel房价数据的标准化整理与统计分析",
        prog="house-price-tool",
    )
    parser.add_argument(
        "-V", "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="显示版本号并退出",
    )
    sub = parser.add_subparsers(dest="command", required=True, help="可用子命令")

    normalize = sub.add_parser(
        "normalize",
        help="把原始表整理为标准长表",
        description="将各种格式的房价Excel文件整理为标准化的长表格式，方便后续分析",
    )
    normalize.add_argument("file", help="输入 Excel 文件路径")
    normalize.add_argument("-s", "--sheet", default=None, help="指定源工作表名称；未指定时取第一个工作表")
    normalize.add_argument("-o", "--output", default=None, help="输出 Excel 文件路径；未指定时自动生成")
    normalize.add_argument("--all", action="store_true", help="扫描全部工作表，而非仅第一个")
    normalize.add_argument("--house-type", default=None, help="为所有数据指定统一房屋类型（如 '高层'）")
    normalize.set_defaults(func=cmd_normalize)

    analyze = sub.add_parser(
        "analyze",
        help="分析标准长表",
        description="对已标准化的长表进行统计分析，生成总价区间、面积分布、详细价格等报表",
    )
    analyze.add_argument("file", help="输入 Excel 文件路径（需为标准化后的长表）")
    analyze.add_argument("-s", "--sheet", required=True, help="指定标准长表所在的工作表名称")
    analyze.add_argument("-i", "--interval", type=int, default=50, help="总价区间宽度，单位万元（默认: 50）")
    analyze.add_argument("-o", "--output", default=None, help="输出 Excel 文件路径；未指定时自动生成")
    analyze.set_defaults(func=cmd_analyze)

    run = sub.add_parser(
        "run",
        help="整理后立即分析（一键完成）",
        description="先将原始数据整理为标准长表，再立即进行统计分析，一步完成全部流程",
    )
    run.add_argument("file", help="输入 Excel 文件路径")
    run.add_argument("-s", "--sheet", default=None, help="指定源工作表名称；未指定时取第一个工作表")
    run.add_argument("--all", action="store_true", help="扫描全部工作表，而非仅第一个")
    run.add_argument("--house-type", default=None, help="为所有数据指定统一房屋类型（如 '高层'）")
    run.add_argument("--analyze-sheet", default=None, help="指定整理后用于分析的工作表名称")
    run.add_argument("--normalized-output", default=None, help="整理阶段的中间输出 Excel 文件路径")
    run.add_argument("-i", "--interval", type=int, default=50, help="总价区间宽度，单位万元（默认: 50）")
    run.add_argument("-o", "--output", default=None, help="最终分析输出 Excel 文件路径；未指定时自动生成")
    run.set_defaults(func=cmd_run)

    return parser


def main() -> None:
    from house_price_tool.analyzer.config import setup_logging
    setup_logging()
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)
