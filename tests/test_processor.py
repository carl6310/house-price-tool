import pytest
import pandas as pd
import numpy as np
from house_price_tool.analyzer.processor import (
    preprocess_data,
    calculate_price_bounds,
    process_price_intervals,
    create_price_detail_table,
    create_unit_type_stats,
    collect_summary_stats,
)
from house_price_tool.analyzer.config import AppConfig

@pytest.fixture
def sample_config():
    return AppConfig()

def test_preprocess_data_normal(sample_config):
    data = pd.DataFrame({
        '幢号': ['1', '1'],
        '单元号': ['1', '2'],
        '室号': ['101', '201'],
        '户型': ['A', None],
        '面积': [100.0, 50.0],
        '总价': [5000000.0, 2500000.0],
    })
    processed = preprocess_data(data, sample_config)
    assert len(processed) == 2
    assert '房号' in processed.columns
    assert '楼层' in processed.columns
    assert '均价' in processed.columns

    assert processed.iloc[0]['均价'] == 50000.0
    assert processed.iloc[1]['户型'] == '未知户型'
    assert processed.iloc[0]['房号'] == '1-101'
    assert processed.iloc[0]['楼层'] == 1
    assert processed.iloc[0]['室号_尾号'] == 1

def test_preprocess_data_missing_area(sample_config):
    data = pd.DataFrame({
        '幢号': ['1'],
        '单元号': ['1'],
        '室号': ['101'],
        '户型': ['A'],
        '面积': [np.nan],
        '总价': [5000000.0],
    })
    processed = preprocess_data(data, sample_config)
    assert len(processed) == 0

def test_preprocess_data_missing_col(sample_config):
    data = pd.DataFrame({'幢号': [1]})
    with pytest.raises(ValueError, match="缺少列"):
        preprocess_data(data, sample_config)

def test_calculate_price_bounds():
    data = pd.DataFrame({'总价': [1200000, 2800000]})
    bounds = calculate_price_bounds(data, 1000000)
    assert bounds == [1000000, 2000000, 3000000]

def test_calculate_price_bounds_empty():
    data = pd.DataFrame({'总价': [np.nan]})
    with pytest.raises(ValueError):
        calculate_price_bounds(data, 1000000)

def test_process_price_intervals():
    data = pd.DataFrame({
        '总价': [1200000, 2800000],
        '单元号': [1, 2],
        '面积': [100.0, 200.0],
        '房号': ['1-101', '2-201'],
        '楼层': [1, 2]
    })
    res = process_price_intervals(data, 1000000)
    assert len(res) == 2
    assert '总价区间' in res.columns
    assert res.iloc[0]['总价区间'] == '100-200万'
    assert res.iloc[0]['套数'] == 1

def test_process_price_intervals_empty():
    data = pd.DataFrame({'总价': [np.nan]})
    with pytest.raises(ValueError):
        process_price_intervals(data, 1000000)

def test_create_price_detail_table():
    data = pd.DataFrame({
        '幢号': [1, 1],
        '单元号': [1, 1],
        '室号_尾号': [1, 1],
        '楼层': [1, 2],
        '均价': [50000.0, 51000.0],
        '总价': [5000000.0, 5100000.0],
        '面积': [100.0, 100.0]
    })
    res = create_price_detail_table(data)
    assert not res.empty
    assert len(res) >= 3

def test_create_unit_type_stats():
    data = pd.DataFrame({
        '户型': ['A', 'B', 'A'],
        '房号': ['1', '2', '3'],
        '均价': [50000.0, 60000.0, 52000.0],
        '总价': [5000000.0, 6000000.0, 5200000.0]
    })
    res = create_unit_type_stats(data)
    assert len(res) == 2
    assert '户型' in res.columns
    assert '套数' in res.columns
    a_stats = res[res['户型'] == 'A'].iloc[0]
    assert a_stats['套数'] == 2
    assert a_stats['单价均价'] == 51000


def test_collect_summary_stats_includes_dashboard_fields():
    data = pd.DataFrame({
        '幢号': ['1', '1', '2'],
        '户型': ['三房', '四房', '三房'],
        '面积': [98.32, 119.23, 89.45],
        '总价': [5780200, 7165600, 5087600],
    })

    stats = collect_summary_stats(data)

    assert stats['total_units'] == 3
    assert stats['buildings'] == 2
    assert stats['unit_types'] == 2
    assert stats['total_area'] == 307.0
    assert stats['min_price'] == 509
    assert stats['max_price'] == 717
