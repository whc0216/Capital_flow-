import pandas as pd
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
input_file = os.path.abspath(os.path.join(current_dir, "..", "data", "raw", "Citycode_1990_2019.csv"))
df_city = pd.read_csv(input_file)

df_city = df_city[df_city['year'] >= 2000]

municipalities = [
    {'year': year, 'city19': '北京市', 'city_code': '110000', 'province': '北京市'}
    for year in df_city['year'].unique()
] + [
    {'year': year, 'city19': '天津市', 'city_code': '120000', 'province': '天津市'}
    for year in df_city['year'].unique()
] + [
    {'year': year, 'city19': '上海市', 'city_code': '310000', 'province': '上海市'}
    for year in df_city['year'].unique()
] + [
    {'year': year, 'city19': '重庆市', 'city_code': '500000', 'province': '重庆市'}
    for year in df_city['year'].unique()
]

municipalities_df = pd.DataFrame(municipalities)
df_city = pd.concat([df_city, municipalities_df]).drop_duplicates(
    subset=['year', 'city19'],
    keep='first'
)

city_pairs = pd.merge(
    df_city,
    df_city,
    on='year',
    suffixes=('_a', '_b')
)

city_pairs = city_pairs[city_pairs['city19_a'] != city_pairs['city19_b']]

panel_data = city_pairs[['province_a', 'city19_a', 'city_code_a', 'province_b', 'city19_b', 'city_code_b', 'year']].rename(
    columns={
        'province_a': 'province_d',
        'city19_a': 'city_d',
        'city_code_a': 'city_d_code',
        'province_b': 'province_o',
        'city19_b': 'city_o',
        'city_code_b': 'city_o_code'
    }
)

output_file = os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "base_panel.csv"))
panel_data.to_csv(output_file, encoding='utf-8', index=False)