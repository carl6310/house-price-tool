"""
核心处理模块 - 数据预处理与各Sheet生成逻辑
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .config import logger, AppConfig, COLS_PER_ROOM


def preprocess_data(data: pd.DataFrame, config: AppConfig) -> pd.DataFrame:
    """
    预处理数据：清洗列名、提取数字、防御性类型转换、计算单价等
    """
    missing_cols = [col for col in config.column_names if col not in data.columns]
    if missing_cols:
        raise ValueError(f"缺少列: {missing_cols}")

    data = data.copy()
    data['户型'] = data['户型'].fillna("未知户型").astype(str)

    # 清洗 幢号、单元号、室号 —— 提取数字
    cols_to_clean = ['幢号', '单元号', '室号']
    try:
        for col in cols_to_clean:
            if col in data.columns:
                extracted = data[col].astype(str).str.extract(r'(\d+)', expand=False)
                data[col] = extracted.fillna('0').astype(int)
    except Exception as e:
        logger.error(f"数据清洗失败: {e}")
        raise ValueError(
            f"数据清洗失败(无法识别数字): 请检查 {cols_to_clean} 列的数据格式。\n错误信息: {e}"
        )

    # 防御性转换：确保 总价/面积 为数值类型
    for col in ['总价', '面积']:
        data[col] = pd.to_numeric(data[col], errors='coerce')
    
    # 丢弃总价或面积为空的行并记录
    invalid_rows = data[data['总价'].isna() | data['面积'].isna()]
    if not invalid_rows.empty:
        logger.warning(f"发现 {len(invalid_rows)} 行总价/面积无法转为数值，已跳过")
        data = data.dropna(subset=['总价', '面积'])

    # 生成辅助列
    data['房号'] = data['单元号'].astype(str) + '-' + data['室号'].astype(str)
    data['楼层'] = data['室号'] // 100
    data['室号_尾号'] = data['室号'] % 100

    # 计算均价（防除零）
    with np.errstate(divide='ignore', invalid='ignore'):
        data['均价'] = data['总价'] / data['面积']
    data['均价'] = data['均价'].replace([np.inf, -np.inf], 0).fillna(0)

    return data


def calculate_price_bounds(data: pd.DataFrame, interval_width: int) -> list[int]:
    """计算总价区间边界"""
    min_val = data['总价'].min()
    max_val = data['总价'].max()
    if pd.isna(min_val):
        raise ValueError("总价数据包含空值，无法计算区间")

    min_price = int(min_val // interval_width) * interval_width
    max_price = int(max_val // interval_width + 1) * interval_width
    return list(range(min_price, max_price + 1, interval_width))


def format_price_interval(lower: int, upper: int) -> str:
    """格式化价格区间标签"""
    return f"{lower // 10000}-{upper // 10000}万"


# --- Sheet 1: 所有总价区间 ---
def process_price_intervals(data: pd.DataFrame, interval_width: int) -> pd.DataFrame:
    """生成"所有总价区间"数据"""
    price_bins = calculate_price_bounds(data, interval_width)

    all_data_list = []
    data_labeled = data.copy()
    data_labeled['interval_idx'] = pd.cut(
        data_labeled['总价'], bins=price_bins, right=False, labels=False
    )

    for i in range(len(price_bins) - 1):
        lower, upper = price_bins[i], price_bins[i + 1]
        current_data = data_labeled[data_labeled['interval_idx'] == i].copy()

        if not current_data.empty:
            current_data['套数'] = len(current_data)
            current_data['总价区间'] = format_price_interval(lower, upper)

            floor_stats = current_data.groupby('单元号')['楼层'].agg(['min', 'max']).reset_index()
            min_f = floor_stats['min'].astype(str)
            max_f = floor_stats['max'].astype(str)
            floor_str = np.where(min_f == max_f, min_f + "F", min_f + "-" + max_f + "F")
            floor_stats['位置'] = floor_stats['单元号'].astype(str) + "单元" + floor_str

            current_data = pd.merge(current_data, floor_stats[['单元号', '位置']], on='单元号', how='left')
            all_data_list.append(current_data)

    if not all_data_list:
        return pd.DataFrame(columns=['总价区间', '套数', '面积', '房号', '房源'])

    all_data = pd.concat(all_data_list, ignore_index=True)

    def join_areas(x):
        unique_areas = sorted(set(int(round(v)) for v in x))
        return ', '.join(map(str, unique_areas))

    def join_rooms(x):
        return ', '.join(str(v) for v in x)

    def join_locs(x):
        return ', '.join(sorted(set(x)))

    result = all_data.groupby('总价区间', as_index=False).agg({
        '套数': 'first',
        '面积': join_areas,
        '房号': join_rooms,
        '位置': join_locs
    }).rename(columns={'位置': '房源'})

    return result


# --- Sheet 2: 总价面积分布 ---
def create_price_area_table(data: pd.DataFrame, interval_width: int) -> pd.DataFrame:
    """生成"总价面积分布"表（使用 pivot_table）"""
    price_bins = calculate_price_bounds(data, interval_width)
    price_labels = [
        format_price_interval(price_bins[i], price_bins[i + 1])
        for i in range(len(price_bins) - 1)
    ]

    data = data.copy()
    data['总价区间'] = pd.cut(
        data['总价'], bins=price_bins, labels=price_labels, 
        right=False, include_lowest=True
    )

    agg_df = data.groupby(['总价区间', '户型'], observed=True).agg({
        '房号': 'count',
        '楼层': ['min', 'max']
    }).reset_index()
    agg_df.columns = ['总价区间', '户型', 'count', 'min_floor', 'max_floor']

    def format_cell(row):
        if row['count'] == 0:
            return ""
        min_f, max_f = row['min_floor'], row['max_floor']
        floor_str = f"{min_f}F" if min_f == max_f else f"{min_f}-{max_f}F"
        return f"{row['count']}套 {floor_str}"

    agg_df['content'] = agg_df.apply(format_cell, axis=1)

    cross_table = agg_df.pivot_table(
        index='总价区间', columns='户型', values='content',
        aggfunc='first', observed=False
    ).fillna("")

    cross_table = cross_table.reindex(price_labels).fillna("")

    def sort_unit_types(val):
        s = str(val)
        nums = re.findall(r'\d+\.?\d*', s)
        return float(nums[0]) if nums else 999999

    sorted_cols = sorted(cross_table.columns, key=sort_unit_types)
    cross_table = cross_table[sorted_cols]

    cross_table = cross_table[cross_table.apply(lambda row: any(cell != "" for cell in row), axis=1)]
    cross_table.index.name = '总价分布'

    return cross_table


# --- Sheet 3: 详细价格表 ---
def create_price_detail_table(data: pd.DataFrame) -> pd.DataFrame:
    """生成详细价格表（使用 MultiIndex 加速查找）"""
    rows = []
    groups = sorted(data.groupby(['幢号', '单元号']), key=lambda x: (x[0][0], x[0][1]))

    for (building, unit), group in groups:
        room_suffixes = sorted(group['室号_尾号'].unique(), reverse=True)
        if not room_suffixes:
            continue
        floors = sorted(group['楼层'].unique(), reverse=True)
        total_width = len(room_suffixes) * COLS_PER_ROOM
        
        # 使用 MultiIndex 加速逐格查找
        indexed_group = group.set_index(['室号_尾号', '楼层']).sort_index()

        # 预计算层差
        diff_map: dict[int, dict[int, int]] = {}
        for r_suf in room_suffixes:
            room_data = group[group['室号_尾号'] == r_suf].sort_values('楼层', ascending=False)
            if not room_data.empty:
                diff_map[r_suf] = {}
                prices = room_data['均价'].values
                floor_nums = room_data['楼层'].values
                if len(prices) > 1:
                    diffs = np.round(prices[:-1] - prices[1:]).astype(int)
                    for k, diff in enumerate(diffs):
                        diff_map[r_suf][floor_nums[k]] = diff

        # 表头
        rows.append([f"{building}幢"] + [""] * (total_width - 1))
        rows.append([f"{unit}单元"] + [""] * (total_width - 1))

        row_rooms, row_avgs, row_cols = [], [], []
        for r_suf in room_suffixes:
            r_data = group[group['室号_尾号'] == r_suf]
            avg_price = r_data['均价'].mean() if not r_data.empty else 0

            row_rooms.extend([f"{str(r_suf).zfill(2)}室"] + [""] * (COLS_PER_ROOM - 1))
            row_avgs.extend([f"整列均价: {int(round(avg_price))}元/m²"] + [""] * (COLS_PER_ROOM - 1))
            row_cols.extend(['室号', '面积', '单价', '总价', '层差', '日照'])

        rows.extend([row_rooms, row_avgs, row_cols])

        # 数据行 —— 使用 MultiIndex .loc 查找
        for floor in floors:
            row_data = []
            for r_suf in room_suffixes:
                try:
                    item = indexed_group.loc[(r_suf, floor)].iloc[0] if isinstance(
                        indexed_group.loc[(r_suf, floor)], pd.DataFrame
                    ) else indexed_group.loc[(r_suf, floor)]
                    
                    diff_val = diff_map.get(r_suf, {}).get(floor, "-")
                    row_data.extend([
                        int(f"{floor}{str(r_suf).zfill(2)}"),
                        item['面积'],
                        int(round(item['均价'])),
                        int(round(item['总价'])),
                        diff_val,
                        ""
                    ])
                except KeyError:
                    row_data.extend([""] * COLS_PER_ROOM)
            rows.append(row_data)
        rows.append([""] * total_width)

    return pd.DataFrame(rows)


# --- Sheet 4: 户型统计表 ---
def create_unit_type_stats(data: pd.DataFrame) -> pd.DataFrame:
    """生成户型统计表"""
    stats = data.groupby('户型').agg(
        {'房号': 'count', '均价': ['mean', 'max', 'min'], '总价': ['mean', 'max', 'min']}
    ).reset_index()

    stats.columns = ['户型', '套数', '单价均价', '单价最高价', '单价最低价', '总价均价', '总价最高价', '总价最低价']

    stats['单价均价'] = stats['单价均价'].round().astype(int)
    stats['总价均价_val'] = (stats['总价均价'] / 10000).round().astype(int)

    stats['单价区间'] = (
        stats['单价最高价'].round().astype(int).astype(str) +
        "\n~\n" +
        stats['单价最低价'].round().astype(int).astype(str)
    )
    stats['总价区间'] = (
        (stats['总价最高价'] / 10000).round().astype(int).astype(str) + "万" +
        "\n~\n" +
        (stats['总价最低价'] / 10000).round().astype(int).astype(str) + "万"
    )

    stats['户型'] = stats['户型'].astype(str)
    stats['总价均价'] = stats['总价均价_val'].astype(str) + '万'

    return stats[['户型', '套数', '单价均价', '单价区间', '总价均价', '总价区间']]


# --- Sheet 5: 房价分布 ---
def process_price_distribution(data: pd.DataFrame) -> pd.DataFrame:
    """生成"房价分布"表，返回 DataFrame。"""
    data = data.copy()
    all_rows = []
    groups = sorted(data.groupby(['幢号', '单元号']), key=lambda x: (x[0][0], x[0][1]))

    for (building, unit), group in groups:
        unique_rooms = sorted(group['室号_尾号'].unique())

        row_building, row_unit, row_title = [''], [''], ['房号']
        row_max, row_min, row_avg = ['最高价'], ['最低价'], ['均价']

        for r_num in unique_rooms:
            room_group = group[group['室号_尾号'] == r_num]
            if room_group.empty:
                continue

            max_val = round(room_group['总价'].max() / 10000)
            min_val = round(room_group['总价'].min() / 10000)
            avg_val = int(round(room_group['均价'].mean()))

            row_building.append(f"{building}幢")
            row_unit.append(f"{unit}单元")
            row_title.append(f"{str(r_num).zfill(2)}室")
            row_max.append(f"{int(max_val)}万")
            row_min.append(f"{int(min_val)}万")
            row_avg.append(avg_val)

        all_rows.extend([row_building, row_unit, row_title, row_max, row_min, row_avg, []])

    if all_rows:
        return pd.DataFrame(all_rows)
    return pd.DataFrame()


def collect_summary_stats(data: pd.DataFrame) -> dict:
    """收集处理结果摘要统计"""
    total_area = round(float(data['面积'].sum()), 2)
    min_price = int(round(data['总价'].min() / 10000))
    max_price = int(round(data['总价'].max() / 10000))
    min_area = round(data['面积'].min(), 1)
    max_area = round(data['面积'].max(), 1)
    
    return {
        'total_units': len(data),
        'buildings': data['幢号'].nunique(),
        'unit_types': data['户型'].nunique(),
        'total_area': total_area,
        'min_price': min_price,
        'max_price': max_price,
        'price_range': f"{min_price}万 ~ {max_price}万",
        'area_range': f"{min_area}㎡ ~ {max_area}㎡"
    }
