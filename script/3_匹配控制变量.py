import pandas as pd
import numpy as np
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
excel_file = os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "中国城市数据库4.0版.xlsx"))
panel_file = os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "panel_with_transfer.csv"))

df_city = pd.read_excel(
    excel_file,
    sheet_name="ARIMA填补(慎用)",
    usecols=['city', 'year', '行政区划代码',
             '第二产业增加值(万元)', '第三产业增加值(万元)', '地区生产总值(万元)',
             '地方财政一般预算内支出(万元)', '地方财政一般预算内收入(万元)',
             '户籍人口(万人)', '人均地区生产总值(元)']
)

df_city = df_city[df_city['year'].between(2000, 2019)].assign(
    industry_structure=lambda x: (x['第二产业增加值(万元)'] + x['第三产业增加值(万元)']) / x['地区生产总值(万元)'],
    Fiscal_autonomy=lambda x: x['地方财政一般预算内收入(万元)'] / x['地方财政一般预算内支出(万元)'],
    population_log=lambda x: np.log(x['户籍人口(万人)'].replace(0, np.nan)),
    perGDP_log=lambda x: np.log(x['人均地区生产总值(元)'].replace(0, np.nan))
)

df_panel = pd.read_csv(panel_file)

city_core = df_city[['行政区划代码', 'year', 'industry_structure', 'Fiscal_autonomy', 'population_log', 'perGDP_log']]

df_panel = df_panel.merge(
    city_core.rename(columns={
        '行政区划代码': 'city_d_code',
        'industry_structure': 'industry_structure_d',
        'Fiscal_autonomy': 'Fiscal_autonomy_d',
        'population_log': 'population_log_d',
        'perGDP_log': 'perGDP_log_d'
    }),
    on=['city_d_code', 'year'],
    how='left'
)

df_panel = df_panel.merge(
    city_core.rename(columns={
        '行政区划代码': 'city_o_code',
        'industry_structure': 'industry_structure_o',
        'Fiscal_autonomy': 'Fiscal_autonomy_o',
        'population_log': 'population_log_o',
        'perGDP_log': 'perGDP_log_o'
    }),
    on=['city_o_code', 'year'],
    how='left'
)

unmatched_a = df_panel[df_panel['industry_structure_d'].isna()][['city_d_code', 'city_d']]
unmatched_b = df_panel[df_panel['industry_structure_o'].isna()][['city_o_code', 'city_o']]

unmatched_cities = pd.concat([
    unmatched_a.rename(columns={'city_d_code': 'code', 'city_d': 'name'}),
    unmatched_b.rename(columns={'city_o_code': 'code', 'city_o': 'name'})
]).drop_duplicates(subset=['code'], keep='first')

print("未匹配的城市代码及名称：")
print(unmatched_cities.to_string(index=False))

output_file = os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "panel_with_controls.csv"))
df_panel.to_csv(output_file, encoding='utf-8', index=False)