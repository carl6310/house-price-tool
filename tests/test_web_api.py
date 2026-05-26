from pathlib import Path

import pandas as pd

from house_price_tool.web_api import WebApi


def test_get_analyzable_sheets_preserves_converted_order_after_cache(tmp_path: Path):
    workbook = tmp_path / "result.xlsx"
    source = pd.DataFrame(
        [
            {
                "序号": 1,
                "幢号": "1幢",
                "单元号": "1号",
                "室号": "101",
                "面积": 100,
                "总价": 1000000,
            }
        ]
    )

    with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
        source.to_excel(writer, sheet_name="标准长表", index=False)
        source.to_excel(writer, sheet_name="标准长表_整理后", index=False)

    api = WebApi()
    api._normalized_output = workbook
    api._converted_sheets = ["标准长表_整理后"]

    expected = ["标准长表_整理后", "标准长表"]
    assert api.get_analyzable_sheets() == expected
    assert api.get_analyzable_sheets() == expected
