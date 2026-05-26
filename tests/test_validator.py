import pandas as pd
from house_price_tool.analyzer.validator import (
    validate_input_data,
    _check_duplicates,
    _check_outliers,
)

def test_check_duplicates():
    data = pd.DataFrame({
        '幢号': [1, 1, 2],
        '单元号': [1, 1, 1],
        '室号': [101, 101, 202]
    })
    warnings = _check_duplicates(data)
    assert len(warnings) > 0
    assert "发现 1 组重复记录" in warnings[0]


def test_check_duplicates_allows_text_identifiers():
    data = pd.DataFrame({
        '幢号': ['A座', 'A座'],
        '单元号': ['东单元', '东单元'],
        '室号': ['301/101', '301/101'],
    })
    warnings = _check_duplicates(data)
    assert "A座幢东单元单元301/101室" in warnings[1]

def test_check_outliers_area():
    data = pd.DataFrame({
        '幢号': [1], '单元号': [1], '室号': [101],
        '面积': [0.5]
    })
    warnings = _check_outliers(data)
    assert len(warnings) > 0
    assert "面积 < 1" in warnings[0]

def test_check_outliers_price():
    data = pd.DataFrame({
        '幢号': [1]*10, '单元号': [1]*10, '室号': list(range(10)),
        '面积': [100]*10,
        '总价': [500, 500, 500, 500, 500, 500, 500, 500, 500, 100000] # outlier
    })
    warnings = _check_outliers(data)
    assert len(warnings) > 0
    assert any("总价离群值" in w for w in warnings)

def test_validate_input_data_invalid_chars():
    data = pd.DataFrame({
        '幢号': [1], '单元号': [1], '室号': [101],
        '面积': ['abc'],
        '总价': [5000000]
    })
    res = validate_input_data(data)
    assert not res.passed
    assert any("包含非法字符" in e for e in res.errors)

def test_validate_input_data_non_positive():
    data = pd.DataFrame({
        '幢号': [1], '单元号': [1], '室号': [101],
        '面积': [100],
        '总价': [-5000]
    })
    res = validate_input_data(data)
    assert not res.passed
    assert any("为 0 或负数" in e for e in res.errors)

def test_validate_input_data_price_mismatch():
    data = pd.DataFrame({
        '幢号': [1], '单元号': [1], '室号': [101],
        '面积': [100.0],
        '单价': [50000.0],
        '总价': [100000.0] # Mismatch: 100*50000 = 5000000 != 100000
    })
    res = validate_input_data(data)
    assert not res.passed
    assert any("不匹配" in e for e in res.errors)

def test_validate_input_data_pass():
    data = pd.DataFrame({
        '幢号': [1], '单元号': [1], '室号': [101],
        '面积': [100.0],
        '单价': [50000.0],
        '总价': [5000000.0]
    })
    res = validate_input_data(data)
    assert res.passed
