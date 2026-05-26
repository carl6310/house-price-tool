from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

import house_price_tool.analyzer.report as report_module
from house_price_tool.analyzer.report import analyze_sheet


def test_analyze_sheet_hides_all_price_ranges(tmp_path: Path):
    input_path = tmp_path / "input.xlsx"
    output_path = tmp_path / "output.xlsx"
    source = pd.DataFrame([
        {
            "序号": 1,
            "幢号": "7幢",
            "单元号": "5号",
            "室号": 2901,
            "房屋类型": "住宅",
            "面积": 108.64,
            "单价": 123354,
            "总价": 13401179,
            "户型": "109㎡",
        },
        {
            "序号": 2,
            "幢号": "7幢",
            "单元号": "5号",
            "室号": 2801,
            "房屋类型": "住宅",
            "面积": 108.64,
            "单价": 125854,
            "总价": 13672779,
            "户型": "109㎡",
        },
    ])
    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="整理后", index=False)

    analyze_sheet(input_path, "整理后", output_path, 50)

    workbook = load_workbook(output_path)
    assert workbook["所有总价区间"].sheet_state == "hidden"
    assert workbook["总价面积分布"].sheet_state == "visible"
    assert "核价异常" not in workbook.sheetnames


def test_analyze_sheet_writes_price_check_sheet_for_mismatches(tmp_path: Path):
    input_path = tmp_path / "input.xlsx"
    output_path = tmp_path / "output.xlsx"
    source = pd.DataFrame([
        {
            "序号": 1,
            "幢号": "7幢",
            "单元号": "5号",
            "室号": 2901,
            "房屋类型": "住宅",
            "面积": 100,
            "单价": 100000,
            "总价": 8000000,
            "户型": "100㎡",
        },
        {
            "序号": 2,
            "幢号": "7幢",
            "单元号": "5号",
            "室号": 2801,
            "房屋类型": "住宅",
            "面积": 100,
            "单价": 100000,
            "总价": 10000000,
            "户型": "100㎡",
        },
    ])
    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="整理后", index=False)

    analyze_sheet(input_path, "整理后", output_path, 50)

    workbook = load_workbook(output_path)
    assert "核价异常" in workbook.sheetnames
    check = pd.read_excel(output_path, sheet_name="核价异常")
    assert check[["幢号", "单元号", "室号"]].values.tolist() == [["7幢", "5号", 2901]]
    assert check.iloc[0]["原总价"] == 8000000
    assert check.iloc[0]["计算总价"] == 10000000
    assert check.iloc[0]["差额"] == 2000000


def test_analyze_sheet_raises_when_required_report_sheet_fails(tmp_path: Path, monkeypatch):
    input_path = tmp_path / "input.xlsx"
    output_path = tmp_path / "output.xlsx"
    source = pd.DataFrame([
        {
            "序号": 1,
            "幢号": "7幢",
            "单元号": "5号",
            "室号": 2901,
            "房屋类型": "住宅",
            "面积": 108.64,
            "单价": 123354,
            "总价": 13401179,
            "户型": "109㎡",
        },
    ])
    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="整理后", index=False)

    def fail_detail_table(_data):
        raise ValueError("detail failed")

    monkeypatch.setattr(report_module, "create_price_detail_table", fail_detail_table)

    with pytest.raises(RuntimeError, match="详细价格表: detail failed"):
        analyze_sheet(input_path, "整理后", output_path, 50)
