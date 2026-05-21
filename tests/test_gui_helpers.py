from house_price_tool.gui import _is_analyzable_header


def test_is_analyzable_header_accepts_standard_sheet_headers():
    assert _is_analyzable_header(("序号", "幢号", "单元号", "室号", "房屋类型", "面积", "单价", "总价", "户型"))


def test_is_analyzable_header_accepts_source_aliases():
    assert _is_analyzable_header(("序号", "幢号", "门牌号", "室号", "建筑面积", "单价", "总价"))
    assert _is_analyzable_header(("序号", "门牌", "室号", "面积", "单价", "总价", "户型"))


def test_is_analyzable_header_rejects_report_summaries():
    assert not _is_analyzable_header(("户型", "套数", "面积"))
