import pandas as pd
import numpy as np
import re
import os

# ----------------------
# 数据读取与预处理
# ----------------------
current_dir = os.path.dirname(os.path.abspath(__file__))
data = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "invest_capitalflow_enterprise_type.csv")),
    low_memory=False
)
data = data.reset_index().rename(columns={'index': 'id'}).rename(str.lower, axis=1)
data['year'] = pd.to_datetime(data['establish_time_branch'], errors='coerce').dt.year

data['city_code_sh'] = data['city_code_sh'].astype(str)

city_code = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "Citycode_1990_2019.csv")),
    dtype={'city_code': str}
)

county_code = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "tidy_countycode_1990_2019.csv")),
    dtype={'code': str, 'city_code': str}
)

# ----------------------
# 清洗函数
# ----------------------
def clean_city_code(value):
    if isinstance(value, pd.Series):
        return (
            value.astype(str)
            .str.replace(r'\.0$', '', regex=True)
            .str.replace(r'\D', '', regex=True)
            .replace('', np.nan)
        )
    elif isinstance(value, str):
        cleaned = re.sub(r'\.0$', '', value)
        cleaned = re.sub(r'\D', '', cleaned)
        return cleaned if cleaned else np.nan
    elif pd.isna(value):
        return np.nan
    else:
        raise TypeError(f"不支持的输入类型: {type(value)}")


data['city_code_sh'] = clean_city_code(data['city_code_sh'])
data['county_code_sh'] = clean_city_code(data['county_code_sh'])
city_code['city_code'] = clean_city_code(city_code['city_code'])
county_code['code'] = clean_city_code(county_code['code'])
data.head()
print(data['amount'].sum())

# ----------------------
# 特殊样本
# ----------------------
direct_cities = {
    '11': ('北京市', '110000'), '12': ('天津市', '120000'),
    '31': ('上海市', '310000'), '50': ('重庆市', '500000')
}
special_4digit = {
    '4419': ('东莞市', '441900'), '4420': ('中山市', '442000'),
    '6202': ('嘉峪关市', '620200')
}

direct_county = {
    '41': ('河南省直辖县级区划', '432'),  # 河南
    '42': ('湖北省直辖县级区划', '433'),  # 湖北
    '46': ('海南省直辖县级区划', '434'),  # 海南
    '65': ('新疆省直辖县级区划', '435'),  # 新疆
}

# 为 county_code_sh 创建特殊样本掩码
prefix4_county = data['county_code_sh'].str[:4]
prefix2_county = data['county_code_sh'].str[:2]
special_mask_county = (
    data['county_code_sh'].notna() &
    (prefix2_county.isin(direct_cities.keys()) |
     prefix4_county.isin(special_4digit.keys()) |
     prefix2_county.isin(direct_county.keys()))
)

# 为 city_code_sh 创建特殊样本掩码
prefix4_city = data['city_code_sh'].str[:4]
prefix2_city = data['city_code_sh'].str[:2]
special_mask_city = (
    data['city_code_sh'].notna() &
    (prefix2_city.isin(direct_cities.keys()) |
     prefix4_city.isin(special_4digit.keys()) |
     prefix2_city.isin(direct_county.keys()))
)

# 合并两个掩码
special_mask_sh = special_mask_county | special_mask_city

# 初始化city_info列为空
data['city_info'] = None

# 处理 county_code_branch 的特殊样本
mask_prefix2_county = prefix2_county.isin(direct_cities.keys()) & special_mask_county
data.loc[mask_prefix2_county, 'city_info'] = prefix2_county[mask_prefix2_county].map(direct_cities)

mask_prefix4_county = prefix4_county.isin(special_4digit.keys()) & special_mask_county
data.loc[mask_prefix4_county, 'city_info'] = prefix4_county[mask_prefix4_county].map(special_4digit)

mask_direct_county_county = prefix2_county.isin(direct_county.keys()) & special_mask_county
data.loc[mask_direct_county_county, 'city_info'] = prefix2_county[mask_direct_county_county].map(direct_county)

# 处理 city_code_branch 的特殊样本（仅处理未被 county_code_branch 处理的样本）
mask_prefix2_city = prefix2_city.isin(direct_cities.keys()) & special_mask_city & ~special_mask_county
data.loc[mask_prefix2_city, 'city_info'] = prefix2_city[mask_prefix2_city].map(direct_cities)

mask_prefix4_city = prefix4_city.isin(special_4digit.keys()) & special_mask_city & ~special_mask_county
data.loc[mask_prefix4_city, 'city_info'] = prefix4_city[mask_prefix4_city].map(special_4digit)

mask_direct_county_city = prefix2_city.isin(direct_county.keys()) & special_mask_city & ~special_mask_county
data.loc[mask_direct_county_city, 'city_info'] = prefix2_city[mask_direct_county_city].map(direct_county)

# 应用特殊样本处理结果
city_info_list = data.loc[special_mask_sh, 'city_info'].apply(
    lambda x: (x[0], x[1]) if isinstance(x, tuple) else (None, None)
).tolist()

city_info_df = pd.DataFrame(city_info_list,
                            columns=['city_sh', 'city_code_sh'],  # 改为city_branch
                            index=data[special_mask_sh].index)

data.loc[special_mask_sh, 'city_sh'] = city_info_df['city_sh']  # 直接赋值到city_branch
data.loc[special_mask_sh, 'city_code_sh'] = city_info_df['city_code_sh']
data.loc[special_mask_sh, 'county_sh'] = '市辖区'

# 创建special_matched_branch - 与原始代码格式完全一致
special_matched_sh = data[special_mask_sh].copy()

# 诊断信息保持不变
print("\n===== 特殊样本填充验证 =====")
print(f"特殊样本数: {len(special_matched_sh)}")
print(f"特殊样本city_sh填充率: {special_matched_sh['city_sh'].notna().mean():.2%}")
# ----------------------
# 匹配函数
# ----------------------
def exact_match(df, code_df, code_col, year_col, match_type):
    code_df = code_df.copy().rename(columns={'year': 'code_year'})
    code_col_name = 'code' if match_type == 'county' else 'city_code'
    code_df = code_df.rename(columns={code_col_name: f"{code_col_name}_ref"})

    merged = pd.merge(
        df, code_df,
        left_on=[code_col, year_col],
        right_on=[f"{code_col_name}_ref", 'code_year'],
        how='left'
    )

    if match_type == 'county':
        merged = merged.rename(columns={
            'countyid': 'countyid_matched', 'code_ref': 'county_code_matched',
            'county': 'county_matched', 'city_code': 'city_code_matched',
            'citychn': 'citychn_matched', 'code_year': 'code_year_matched'
        })
    else:
        merged = merged.rename(columns={
            'cityid': 'cityid_matched', 'city_code_ref': 'city_code_matched',
            'citychn': 'citychn_matched', 'prvn_code': 'province_code_matched',
            'proven': 'province_matched', 'code_year': 'code_year_matched'
        })
    return merged


def nearest_year_match(unmatched, code_df, code_col, year_col, match_type):
    code_df = code_df.copy().rename(columns={'year': 'code_year'})
    code_col_name = 'code' if match_type == 'county' else 'city_code'
    code_df = code_df.rename(columns={code_col_name: f"{code_col_name}_ref"})

    # 保留必要列并合并
    if match_type == 'county':
        code_cols = [f"{code_col_name}_ref", 'code_year', 'countyid', 'county', 'city_code', 'citychn', 'type']
    else:
        code_cols = [f"{code_col_name}_ref", 'code_year', 'cityid', 'citychn', 'prvn_code', 'proven']

    existing_cols = [col for col in code_cols if col in code_df.columns]
    code_df = code_df[existing_cols]

    merged = pd.merge(
        unmatched[['id', code_col, year_col]],
        code_df,
        left_on=code_col,
        right_on=f"{code_col_name}_ref",
        how='left'
    )

    # 计算年份差并取最近年份的匹配结果
    merged['year_diff'] = abs(merged[year_col] - merged['code_year'])
    merged = merged.sort_values('year_diff').groupby('id').first().reset_index()
    merged = merged.drop(columns=['year_diff'], errors='ignore')

    # 重命名列（核心修复：县级匹配时使用实际匹配到的code_ref作为county_code_matched）
    if match_type == 'county':
        merged = merged.rename(columns={
            'countyid': 'countyid_matched',
            'code_year': 'code_year_matched',
            'county': 'county_matched',
            'city_code': 'city_code_matched',
            'citychn': 'citychn_matched',
            f"{code_col_name}_ref": 'county_code_matched'  # 关键修复：使用匹配到的代码
        })
    else:
        merged = merged.rename(columns={
            'cityid': 'cityid_matched',
            'code_year': 'code_year_matched',
            'citychn': 'citychn_matched',
            'prvn_code': 'province_code_matched',
            'proven': 'province_matched',
            f"{code_col_name}_ref": 'city_code_matched'
        })

    # 保留目标列
    if match_type == 'county':
        target_columns = [
            'id', 'countyid_matched', 'code_year_matched',
            'county_code_matched', 'county_matched',
            'city_code_matched', 'citychn_matched'
        ]
        merged = merged[target_columns]

    return merged

# ----------------------
# 第一阶段：county_code存在的样本匹配（最终修复版）
# ----------------------
print("\n===== 第一阶段：county_code存在的样本匹配 =====")

county_samples_sh = data[
    ~special_mask_sh &
    data['county_code_sh'].notna()
].copy().reset_index(drop=True)  # 原始样本重置索引
print(f"county_code存在的样本数: {len(county_samples_sh)}")
print(county_samples_sh['amount'].sum())

county_exact_sh = exact_match(county_samples_sh, county_code, 'county_code_sh', 'year', 'county')
county_matched_exact = county_exact_sh.dropna(subset=['countyid_matched']).reset_index(drop=True)  # 精确匹配结果重置索引
print(f"county精确匹配成功数: {len(county_matched_exact)}")

county_unmatched_sh = county_exact_sh[county_exact_sh['countyid_matched'].isna()].reset_index(drop=True)  # 未匹配样本重置索引
county_near_sh = nearest_year_match(county_unmatched_sh, county_code, 'county_code_sh', 'year', 'county').reset_index(drop=True)  # 模糊匹配结果重置索引
print(f"county模糊匹配成功数: {len(county_near_sh)}")

# 合并时强制生成新索引（关键修复）
county_final_sh = pd.concat([county_matched_exact, county_near_sh], ignore_index=True)

# ----------------------
# 第二阶段：county_code不存在但city_code存在的样本匹配
# ----------------------
print("\n===== 第二阶段：county_code不存在但city_code存在的样本匹配 =====")

city_samples_sh = data[
    data['county_code_sh'].isnull() &
    data['city_code_sh'].notnull() &
    ~special_mask_sh
].copy()
print(f"county缺失但city有效的样本数: {len(city_samples_sh)}")

city_samples_sh['city_code_6dig'] = city_samples_sh['city_code_sh'].apply(
    lambda x: x + '00' if len(x) == 4 else x
)

city_exact_sh = exact_match(city_samples_sh, city_code, 'city_code_6dig', 'year', 'city')
city_matched_exact = city_exact_sh.dropna(subset=['cityid_matched'])
print(f"city精确匹配成功数: {len(city_matched_exact)}")

city_unmatched_sh = city_exact_sh[city_exact_sh['cityid_matched'].isna()]
city_near_sh = nearest_year_match(city_unmatched_sh, city_code, 'city_code_6dig', 'year', 'city')
print(f"city模糊匹配成功数: {len(city_near_sh)}")

city_final_sh = pd.concat([city_matched_exact, city_near_sh], ignore_index=True)

# 检查县级匹配结果的citychn_matched非空率
county_valid_rate = county_final_sh['citychn_matched'].notna().mean()
print(f"县级匹配结果中citychn_matched非空率: {county_valid_rate:.2%}")

# 检查市级匹配结果的city19_matched非空率
city_valid_rate = city_final_sh['citychn_matched'].notna().mean()
print(f"市级匹配结果中city19_matched非空率: {city_valid_rate:.2%}")

# ----------------------
# 合并所有匹配结果
# ----------------------
all_matched_sh = pd.concat([
    special_matched_sh.reset_index(drop=True),
    county_final_sh.reset_index(drop=True),
    city_final_sh.reset_index(drop=True)
], ignore_index=True)

# ----------------------
# 合并所有结果+重复匹配检查
# ----------------------
duplicates_sh = all_matched_sh[all_matched_sh.duplicated(subset='id', keep=False)]
duplicate_count_sh = len(duplicates_sh)
print("\n===== 重复匹配检查 =====")
print(f"重复匹配样本数: {duplicate_count_sh}")
if duplicate_count_sh > 0:
    print(f"重复ID示例: {duplicates_sh['id'].unique()[:5]}")

# ----------------------
# 最终统计
# ----------------------
total_samples_sh = len(data)
matched_count_sh = len(all_matched_sh)
unmatched_count_sh = total_samples_sh - matched_count_sh

print("\n===== 最终匹配统计 =====")
print(f"总样本数: {total_samples_sh}")
print(f"匹配成功数: {matched_count_sh} ({matched_count_sh / total_samples_sh:.2%})")
print(f"未匹配数: {unmatched_count_sh} ({unmatched_count_sh / total_samples_sh:.2%})")
print("--- 分类型匹配 ---")
print(f"特殊样本数: {len(special_matched_sh)} ")  # 新增统计
print(f"county匹配数: {len(county_final_sh)} (精确: {len(county_matched_exact)}, 模糊: {len(county_near_sh)})")
print(f"city匹配数: {len(city_final_sh)} (精确: {len(city_matched_exact)}, 模糊: {len(city_near_sh)})")

unmatched_sh = data[~data['id'].isin(all_matched_sh['id'])]  # 提取未匹配样本
all_matched_sh = pd.concat([all_matched_sh, unmatched_sh], ignore_index=True)  # 合并所有样本

# ----------------------
# 整合匹配结果到city_branch（四阶段优先级填充）
# ----------------------
print("\n===== 开始整合city_sh（四阶段优先级） =====")

data['city_sh'] = pd.Series(dtype='object')  # 初始化city_sh列为空值

# ----------------------
# 阶段1：填充特殊样本的city_branch（最高优先级）
# ----------------------
if not special_matched_sh.empty:
    data.loc[
        special_matched_sh['id'],  # 特殊样本的id
        'city_sh'
    ] = special_matched_sh['city_sh'].values  # 直接使用特殊样本已生成的city_branch

# 阶段1填充后
stage1_filled = data['city_sh'].notna().sum()
print(f"阶段1（特殊样本）填充数: {stage1_filled}")
# ----------------------
# 阶段2：填充县级匹配的city_sh（包括精确匹配和模糊匹配）
# ----------------------
county_valid = county_final_sh[county_final_sh['citychn_matched'].notna()]
if not county_valid.empty:
    data.loc[
        county_valid['id'],
        'city_sh'
    ] = county_valid['citychn_matched'].values

# 阶段2填充后
stage2_filled = data['city_sh'].notna().sum() - stage1_filled
print(f"阶段2（县级匹配）填充数: {stage2_filled} ")

# ----------------------
# 阶段3：填充市级匹配的city_sh（包括精确匹配和模糊匹配）
# ----------------------
city_valid = city_final_sh[city_final_sh['citychn_matched'].notna()]
if not city_valid.empty:
    data.loc[
        city_valid['id'],
        'city_sh'
    ] = city_valid['citychn_matched'].values

# 阶段3填充后
stage3_filled = data['city_sh'].notna().sum() - (stage1_filled + stage2_filled)
print(f"阶段3（市级匹配）填充数: {stage3_filled} ")


# ----------------------
# 阶段4：填充county_code暴力匹配的city_sh（优先级高于city暴力匹配）
# ----------------------
print("\n===== 阶段4：county_code暴力匹配补填充 =====")

# 加载县级参考表（假设路径正确，根据实际情况调整）
county_code_violent = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "tidy_countycode_1990_2019.csv")),
    usecols=['code', 'citychn'],  # 假设参考表中code是县级编码，citychn是对应的市级名称
    dtype={'code': str}
).drop_duplicates(subset='code', keep='first')  # 去重，避免重复匹配

# 筛选需要county_code暴力匹配的样本：city_sh未填充 + county_code_sh存在
county_to_fill = data[
    (data['city_sh'].isna()) &  # city_sh未填充
    data['county_code_sh'].notna()  # county_code_sh存在
    ][['id', 'county_code_sh']].copy()

print(f"待county_code暴力匹配样本数: {len(county_to_fill)}")

if not county_to_fill.empty:
    # 清洗county_code_sh：补全为6位（例如4位编码补00，5位补0）
    county_to_fill['county_code_clean'] = county_to_fill['county_code_sh'].apply(
        lambda x: x.ljust(6, '0') if len(x) < 6 else x
    )

    # 暴力匹配：county_code_clean与参考表code字段匹配
    county_matched_violent = pd.merge(
        county_to_fill, county_code_violent,
        left_on='county_code_clean',
        right_on='code',
        how='left',
        validate='m:1'  # 确保一对一匹配
    )

    # 提取匹配成功的样本（citychn非空）
    county_valid_violent = county_matched_violent[
        county_matched_violent['citychn'].notna()
    ][['id', 'citychn']]  # 获取市级名称字段

    print(f"county_code暴力匹配成功数: {len(county_valid_violent)}")

    # 填充到city_sh列（优先于后续city暴力匹配）
    data.loc[county_valid_violent['id'], 'city_sh'] = county_valid_violent['citychn'].values

# ----------------------
# 阶段5：填充city_code暴力匹配的city_sh（原逻辑，仅处理剩余未填充样本）
# ----------------------
print("\n===== 阶段5：city_code暴力匹配补填充 =====")

city_code_violent = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "Citycode_1990_2019.csv")),
    usecols=['city_code', 'citychn'],
    dtype={'city_code': str}
).drop_duplicates(subset='city_code', keep='first')

# 筛选需要city_code暴力匹配的样本：city_sh仍未填充 + city_code_sh存在
city_to_fill = data[
    (data['city_sh'].isna()) &  # 未被county暴力匹配填充
    data['city_code_sh'].notna()  # city_code_sh存在
    ][['id', 'city_code_sh']].copy()

print(f"待city_code暴力匹配样本数: {len(city_to_fill)}")

if not city_to_fill.empty:
    city_to_fill['city_code_6dig'] = city_to_fill['city_code_sh'].apply(
        lambda x: x + '00' if len(x) == 4 else x  # 4位补00，其他保持原样
    )
    city_matched_violent = pd.merge(
        city_to_fill, city_code_violent,
        left_on='city_code_6dig',
        right_on='city_code',
        how='left',
        validate='m:1'
    )
    city_valid_violent = city_matched_violent[
        city_matched_violent['citychn'].notna()
    ][['id', 'citychn']]

    print(f"city_code暴力匹配成功数: {len(city_valid_violent)}")
    data.loc[city_valid_violent['id'], 'city_sh'] = city_valid_violent['citychn'].values

# ======================
# 县名填充逻辑
# ======================
# 阶段A：填充县级匹配的county_sh（包括精确匹配和模糊匹配）
county_valid = county_final_sh[county_final_sh['county_matched'].notna()]
if not county_valid.empty:
    data.loc[
        county_valid['id'],  # 根据id定位到原始数据中的行
        'county_sh'
    ] = county_valid['county_matched'].values  # 将匹配到的县名赋值给county_sh

# 查看填充结果
print(f"县级匹配的county_sh填充数: {len(county_valid)}")

# ----------------------
# 最终诊断
# ----------------------
print("\n===== city_sh填充统计 =====")
print(f"总填充数: {data['city_sh'].notna().sum()}")
print(f"未填充数: {data['city_sh'].isna().sum()}")
print(f"填充率: {data['city_sh'].notna().mean():.2%}")

# ----------------------
# 添加county_type列
# ----------------------
# 初始化county_type列为None
data['county_type'] = None

# 1. 特殊样本填充为'Special'
data.loc[special_mask_sh, 'county_type'] = 'Special'

# 2. 县代码匹配成功的样本填充county_code中的type
# 提取county_code中的code与type映射关系
code_type_map = county_code.set_index('code')['type'].to_dict()

# 筛选县代码匹配成功的样本（county_matched非空）
county_type_valid = county_final_sh[county_final_sh['county_matched'].notna()].copy()
# 从映射表中获取对应的type
county_type_valid['type_matched'] = county_type_valid['county_code_matched'].map(code_type_map)

# 填充到data中
data.loc[county_type_valid['id'], 'county_type'] = county_type_valid['type_matched'].values

# ----------------------
# 保存结果
# ----------------------
data.to_csv(os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "sh.csv")), encoding='utf-8', index=False)