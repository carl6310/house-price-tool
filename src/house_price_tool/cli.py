from __future__ import annotations

import argparse
from pathlib import Path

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


def cmd_normalize(args: argparse.Namespace) -> None:
    input_path = Path(args.file).expanduser()
    output_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, "整理后")
    converted, skipped = normalize_workbook(
        input_path=input_path,
        output_path=output_path,
        source_sheet=args.sheet,
        all_sheets=args.all,
        default_house_type=args.house_type,
    )
    print(f"输出: {output_path}")
    _print_normalize_report(converted, skipped)


def cmd_analyze(args: argparse.Namespace) -> None:
    input_path = Path(args.file).expanduser()
    output_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, "分析后")
    summary = analyze_sheet(input_path, args.sheet, output_path, args.interval)
    print(f"输出: {output_path}")
    print(f"套数: {summary['total_units']}, 楼幢: {summary['buildings']}, 户型: {summary['unit_types']}")


def cmd_run(args: argparse.Namespace) -> None:
    input_path = Path(args.file).expanduser()
    final_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, "整理分析后")
    normalized_path = Path(args.normalized_output).expanduser() if args.normalized_output else final_path
    converted, skipped = normalize_workbook(
        input_path=input_path,
        output_path=normalized_path,
        source_sheet=args.sheet,
        all_sheets=args.all,
        default_house_type=args.house_type,
    )
    _print_normalize_report(converted, skipped)
    if not converted:
        raise SystemExit("没有可分析的整理结果。")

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="房价表整理与分析工具 v2")
    sub = parser.add_subparsers(dest="command", required=True)

    normalize = sub.add_parser("normalize", help="把原始表整理为标准长表")
    normalize.add_argument("file", help="输入 Excel")
    normalize.add_argument("-s", "--sheet", default=None, help="源工作表；未指定时取第一个")
    normalize.add_argument("-o", "--output", default=None, help="输出 Excel")
    normalize.add_argument("--all", action="store_true", help="扫描全部工作表")
    normalize.add_argument("--house-type", default=None, help="统一房屋类型")
    normalize.set_defaults(func=cmd_normalize)

    analyze = sub.add_parser("analyze", help="分析标准长表")
    analyze.add_argument("file", help="输入 Excel")
    analyze.add_argument("-s", "--sheet", required=True, help="标准长表工作表")
    analyze.add_argument("-i", "--interval", type=int, default=50, help="总价区间宽度，单位万元")
    analyze.add_argument("-o", "--output", default=None, help="输出 Excel")
    analyze.set_defaults(func=cmd_analyze)

    run = sub.add_parser("run", help="整理后立即分析")
    run.add_argument("file", help="输入 Excel")
    run.add_argument("-s", "--sheet", default=None, help="源工作表；未指定时取第一个")
    run.add_argument("--all", action="store_true", help="扫描全部工作表")
    run.add_argument("--house-type", default=None, help="统一房屋类型")
    run.add_argument("--analyze-sheet", default=None, help="指定整理后的工作表用于分析")
    run.add_argument("--normalized-output", default=None, help="整理阶段输出 Excel")
    run.add_argument("-i", "--interval", type=int, default=50, help="总价区间宽度，单位万元")
    run.add_argument("-o", "--output", default=None, help="最终分析输出 Excel")
    run.set_defaults(func=cmd_run)

    return parser


def main() -> None:
    from house_price_tool.analyzer.config import setup_logging
    setup_logging()
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)
