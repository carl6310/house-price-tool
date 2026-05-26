from pathlib import Path

import pandas as pd

from house_price_tool.normalizers.registry import _safe_sheet_name, normalize_workbook


def test_normalize_workbook_preserves_edited_house_types(tmp_path: Path):
    input_path = tmp_path / "source.xlsx"
    output_path = tmp_path / "source_整理分析后.xlsx"

    source = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "建筑面积", "单价", "总价", "户型"],
        [1, "3幢", "8号", 901, 138.09, 125513, 17332091, "138㎡"],
        [2, "3幢", "8号", 902, 139.02, 126513, 17587838, "139㎡"],
    ])
    edited = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "房屋类型", "面积", "单价", "总价", "户型"],
        [1, "3幢", "8号", 901, "住宅", 138.09, 125513, 17332091, "A户型"],
        [2, "3幢", "8号", 902, "住宅", 139.02, 126513, 17587838, "B户型"],
    ])

    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="一房一价", index=False, header=False)
    output_path.write_bytes(input_path.read_bytes())
    with pd.ExcelWriter(output_path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
        edited.to_excel(writer, sheet_name="一房一价_整理后", index=False, header=False)

    converted, skipped = normalize_workbook(input_path, output_path, all_sheets=True)

    assert not skipped
    assert converted[0].rows == 2
    result = pd.read_excel(output_path, sheet_name="一房一价_整理后")
    assert result["户型"].tolist() == ["A户型", "B户型"]


def test_normalize_workbook_writes_multiple_converted_sheets(tmp_path: Path):
    input_path = tmp_path / "source.xlsx"
    output_path = tmp_path / "source_整理后.xlsx"
    source = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "建筑面积", "单价", "总价", "户型"],
        [1, "3幢", "8号", 901, 138.09, 125513, 17332091, "138㎡"],
    ])

    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="一房一价A", index=False, header=False)
        source.to_excel(writer, sheet_name="一房一价B", index=False, header=False)

    converted, skipped = normalize_workbook(input_path, output_path, all_sheets=True)

    assert not skipped
    assert [item.output_sheet for item in converted] == ["一房一价A_整理后", "一房一价B_整理后"]
    first = pd.read_excel(output_path, sheet_name="一房一价A_整理后")
    second = pd.read_excel(output_path, sheet_name="一房一价B_整理后")
    assert len(first) == 1
    assert len(second) == 1


def test_safe_sheet_name_does_not_chain_normalized_suffixes():
    assert _safe_sheet_name("标准长表") == "标准长表_整理后"
    assert _safe_sheet_name("标准长表_整理后") == "标准长表_整理后"
    assert _safe_sheet_name("标准长表_整理后_整理后") == "标准长表_整理后"


def test_normalize_workbook_skips_duplicate_generated_sheet_name(tmp_path: Path):
    input_path = tmp_path / "source_整理后.xlsx"
    output_path = tmp_path / "source_整理后.xlsx"
    source = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "建筑面积", "单价", "总价", "户型"],
        [1, "1幢", "1号", 101, 100, 10000, 1000000, "三房"],
    ])

    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="标准长表", index=False, header=False)
        source.to_excel(writer, sheet_name="标准长表_整理后", index=False, header=False)

    converted, skipped = normalize_workbook(input_path, output_path, all_sheets=True)

    assert [item.output_sheet for item in converted] == ["标准长表_整理后"]
    assert [item.source_sheet for item in skipped] == ["标准长表_整理后"]
    assert "重名" in skipped[0].reason


def test_normalize_workbook_removes_stale_chained_sheets(tmp_path: Path):
    input_path = tmp_path / "source_整理后.xlsx"
    output_path = tmp_path / "source_整理后.xlsx"
    source = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "建筑面积", "单价", "总价", "户型"],
        [1, "1幢", "1号", 101, 100, 10000, 1000000, "三房"],
    ])

    with pd.ExcelWriter(input_path, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="标准长表", index=False, header=False)
        source.to_excel(writer, sheet_name="标准长表_整理后_整理后", index=False, header=False)

    converted, skipped = normalize_workbook(input_path, output_path, source_sheet="标准长表", all_sheets=False)

    assert [item.output_sheet for item in converted] == ["标准长表_整理后"]
    assert any(item.source_sheet == "标准长表_整理后_整理后" and "清理" in item.reason for item in skipped)
    sheet_names = pd.ExcelFile(output_path).sheet_names
    assert "标准长表_整理后" in sheet_names
    assert "标准长表_整理后_整理后" not in sheet_names
