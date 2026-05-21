import pandas as pd

from house_price_tool.normalizers.registry import normalize_dataframe
from house_price_tool.schema import STANDARD_COLUMNS


def test_floor_matrix_normalizer():
    raw = pd.DataFrame([
        [None, None, None, "16幢", None, None, None, None],
        [None, None, None, "48号", None, None, None, None],
        [None, None, None, "层次(实际)", "室号", "建筑面积", "单价", "总价"],
        [None, None, None, "17F", 2002, 135.11, 64405.03, 8701763],
        [None, None, None, "1F", "架空层", None, None, None],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "floor_matrix"
    assert list(result.columns) == STANDARD_COLUMNS
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": "16幢",
        "单元号": "48号",
        "室号": 2002,
        "房屋类型": "公寓",
        "面积": 135.11,
        "单价": 64405.03,
        "总价": 8701763,
        "户型": "135㎡",
    }


def test_standard_header_accepts_area_alias():
    raw = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "建筑面积", "单价", "总价", "户型"],
        [18, "3幢", "2号", 301, 260.1, 166965, 43427597, 266],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "standard"
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": "3幢",
        "单元号": "2号",
        "室号": 301,
        "房屋类型": "公寓",
        "面积": 260.1,
        "单价": 166965,
        "总价": 43427597,
        "户型": 266,
    }


def test_standard_header_can_infer_missing_unit_type_from_area():
    raw = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "实际层", "名义层", "建筑面积", "单价", "总价"],
        [1, 2, 31, 101, 1, 1, 189.01, 130386, 24644258],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "standard"
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": 2,
        "单元号": 31,
        "室号": 101,
        "房屋类型": "公寓",
        "面积": 189.01,
        "单价": 130386,
        "总价": 24644258,
        "户型": "189㎡",
    }


def test_standard_header_accepts_door_column_without_building():
    raw = pd.DataFrame([
        ["序号", "门牌", "室号", "面积", "单价", "总价", "精装/毛坯", "户型"],
        [1, 1, 301, 149.26, 120012, 17912991, "精装", 149],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "standard"
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": 1,
        "单元号": 1,
        "室号": 301,
        "房屋类型": "公寓",
        "面积": 149.26,
        "单价": 120012,
        "总价": 17912991,
        "户型": 149,
    }


def test_standard_rows_sort_by_unit_room_suffix_then_floor():
    raw = pd.DataFrame([
        ["序号", "幢号", "单元号", "室号", "建筑面积", "单价", "总价", "户型"],
        [1, "7幢", "6号", 2902, 108.28, 120354, 13031931, "108㎡"],
        [2, "7幢", "6号", 2901, 108.25, 116354, 12595321, "108㎡"],
        [3, "7幢", "6号", 2802, 108.28, 123354, 13356771, "108㎡"],
        [4, "7幢", "6号", 2801, 108.25, 118854, 12865946, "108㎡"],
        [5, "7幢", "5号", 2902, 108.6, 116854, 12690344, "109㎡"],
        [6, "7幢", "5号", 2901, 108.64, 123354, 13401179, "109㎡"],
    ])

    _, result = normalize_dataframe(raw)

    assert result[["单元号", "室号"]].values.tolist() == [
        ["5号", 2901],
        ["5号", 2902],
        ["6号", 2901],
        ["6号", 2801],
        ["6号", 2902],
        ["6号", 2802],
    ]


def test_horizontal_blocks_normalizer():
    raw = pd.DataFrame([
        [None, None, "4幢", None, None],
        [None, None, "单元号", "14号", None],
        [None, "上叠", "房号", "14-302", "14-301"],
        [None, None, "上叠建面", 190.65, 171.63],
        [None, None, "单价", 92157.96, 88988.68],
        [None, None, "总价", 17569915, 15273127],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "horizontal_blocks"
    assert len(result) == 2
    assert result.iloc[0]["户型"] == "上叠"
    assert result.iloc[0]["房屋类型"] == "叠墅"


def test_floor_room_grid_normalizer():
    raw = pd.DataFrame([
        [None, "7幢", None, None, None, None, None, None, None],
        ["单元号", "6号", None, None, None, "5号", None, None, None],
        ["楼层", "房号", "面积", "单价", "总价", "房号", "面积", "单价", "总价"],
        ["29（26）", "6-2902", 108.28, 120353.998, 13031931, "5-2902", 108.6, 116853.996, 12690344],
        ["28（25）", "6-2802", 108.28, 123353.998, 13356771, "5-2802", 108.6, 119353.996, 12961844],
        [None, None, 216.56, 121853.998, 26388702, None, 217.2, 118103.996, 25652188],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "floor_room_grid"
    assert len(result) == 4
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": "7幢",
        "单元号": "5号",
        "室号": 2902,
        "房屋类型": "住宅",
        "面积": 108.6,
        "单价": 116854.0,
        "总价": 12690344,
        "户型": "109㎡",
    }


def test_floor_room_grid_normalizer_handles_missing_room_header_and_column_buildings():
    raw = pd.DataFrame([
        [None, "6幢", None, None, None, None, None, None, None, None, "7幢", None, None, None],
        [None, "13号", None, None, None, None, None, None, None, None, None, "8号", None, None],
        [None, None, "02", None, None, None, "01", None, None, None, None, "01", None, None],
        ["楼层", None, "面积", "单价", "总价", None, "面积", "单价", "总价", None, None, "面积", "单价", "总价"],
        ["16F", "13-1602", 144.46, 70667.83, 10208674, "13-1601", 186.76, 73654.55, 13755723, None, "8-1601", 189.48, 75237.18, 14255940],
        ["15F", "13-1502", 144.46, 72167.83, 10425364, "13-1501", 186.76, 75154.55, 14035863, None, "8-1501", 189.48, 76737.18, 14540160],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "floor_room_grid"
    assert result[["幢号", "单元号", "室号"]].values.tolist() == [
        ["6幢", "13号", 1601],
        ["6幢", "13号", 1501],
        ["6幢", "13号", 1602],
        ["6幢", "13号", 1502],
        ["7幢", "8号", 1601],
        ["7幢", "8号", 1501],
    ]


def test_actual_floor_matrix_normalizer():
    raw = pd.DataFrame([
        ["实际楼层", "3#", None, None, None, None, None, None, None],
        [None, "8号", None, None, None, None, None, None, None],
        [None, "02室", None, None, None, "01室", None, None, None],
        [None, "室号", "建筑面积", "单价", "总价", "室号", "建筑面积", "单价", "总价"],
        ["8F", 902, 139.02, 126513, 17587838, 901, 138.09, 125513, 17332091],
        ["7F", 802, 139.02, 128513, 17865878, 801, 138.09, 127513, 17608271],
        ["1F", 101, 137.66, 108913, 14992964, "架空层", None, None, None],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "actual_floor_matrix"
    assert result[["单元号", "室号"]].values.tolist() == [
        ["8号", 901],
        ["8号", 801],
        ["8号", 101],
        ["8号", 902],
        ["8号", 802],
    ]
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": "3幢",
        "单元号": "8号",
        "室号": 901,
        "房屋类型": "住宅",
        "面积": 138.09,
        "单价": 125513.0,
        "总价": 17332091,
        "户型": "138㎡",
    }


def test_customer_intent_grid_normalizer_handles_mixed_blocks():
    raw = pd.DataFrame([
        [None, "3幢（二批次）", None, None, None, None, None, None, None],
        [None, "19号", None, None, None, "20号", None, None, None],
        [None, "02室", None, None, None, "01室", None, None, None],
        [None, "房号", "面积（㎡）", "单价（元/㎡）", "总价（元）", "房号", "面积（㎡）", "单价（元/㎡）", "总价（元）"],
        [None, 702, 104.78, 129311, 13549207, 701, 127.43, 129545, 16507919],
        [None, "叠加", None, None, None, None, None, None, None],
        [None, "楼幢号", "20幢（二批次）", None, None, None, None, None, None],
        [None, "楼层", "门牌号", "面积（㎡）", "单价（元/㎡）", "总价（元）", None, None, None],
        [None, "3F", "108号", 184.21, 137523, 25333112, None, None, None],
        [None, "联排", None, None, None, None, None, None, None],
        [None, "27#（二批次）", None, None, None, None, None, None, None],
        [None, "29号", None, None, None, None, None, None, None],
        [None, "面积（㎡）", "单价（元/㎡）", "总价（元）", None, None, None, None, None],
        [None, 221.59, 154502, 34236098, None, None, None, None, None],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "customer_intent_grid"
    assert result[["幢号", "单元号", "室号", "房屋类型"]].values.tolist() == [
        ["3幢", "19号", 702, "住宅"],
        ["3幢", "20号", 701, "住宅"],
        ["20幢", "108号", 301, "叠墅"],
        ["27幢", "29号", 101, "联排"],
    ]


def test_filing_price_grid_normalizer():
    raw = pd.DataFrame([
        ["C4（32地块4幢）", None, None, None, None, None, None, None],
        ["10号", None, None, None, "9号", None, None, None],
        ["房号", "建筑面积", "单价（元/㎡）", "备案价（元）", "房号", "建筑面积", "单价（元/㎡）", "备案价（元）"],
        ["C4-10-1702", 129.54, 53516, 6932463, "C4-9-1702", 112.92, 55776, 6298226],
        ["架空层", None, None, None, "C4-9-202", 112.92, 51176, 5778794],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "filing_price_grid"
    assert result[["单元号", "室号"]].values.tolist() == [
        ["9号", 1702],
        ["9号", 202],
        ["10号", 1702],
    ]
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": "4幢",
        "单元号": "9号",
        "室号": 1702,
        "房屋类型": "住宅",
        "面积": 112.92,
        "单价": 55776.0,
        "总价": 6298226,
        "户型": "113㎡",
    }


def test_vertical_detail_normalizer():
    raw = pd.DataFrame([
        [None, "4#东边套", None, None, None, None, None],
        [None, "01", None, None, None, None, None],
        [None, "房号", "户型", "室号", "预测面积", "单价", "总价"],
        [None, "5-2901", "A1", 25, 191.67, 154766, 29663999],
        [None, "合计/均价", None, None, 191.67, 154766, 29663999],
    ])

    parser, result = normalize_dataframe(raw)

    assert parser == "vertical_detail"
    assert result.iloc[0].to_dict() == {
        "序号": 1,
        "幢号": "4幢",
        "单元号": "5号",
        "室号": 2901,
        "房屋类型": "公寓",
        "面积": 191.67,
        "单价": 154766.0,
        "总价": 29663999,
        "户型": "A1",
    }
