import pandas as pd
import itertools
import os

PROVINCE_CAPITAL = {
    "北京市": "北京市", "天津市": "天津市", "上海市": "上海市", "重庆市": "重庆市",
    "河北省": "石家庄市", "山西省": "太原市", "辽宁省": "沈阳市", "吉林省": "长春市",
    "黑龙江省": "哈尔滨市", "江苏省": "南京市", "浙江省": "杭州市", "安徽省": "合肥市",
    "福建省": "福州市", "江西省": "南昌市", "山东省": "济南市", "河南省": "郑州市",
    "湖北省": "武汉市", "湖南省": "长沙市", "广东省": "广州市", "海南省": "海口市",
    "四川省": "成都市", "贵州省": "贵阳市", "云南省": "昆明市", "陕西省": "西安市",
    "甘肃省": "兰州市", "青海省": "西宁市", "台湾省": "台北市",
    "内蒙古自治区": "呼和浩特市", "广西壮族自治区": "南宁市", "西藏自治区": "拉萨市",
    "宁夏回族自治区": "银川市", "新疆维吾尔自治区": "乌鲁木齐市"
}

current_dir = os.path.dirname(os.path.abspath(__file__))
LEADERSHIP_FILE = os.path.abspath(os.path.join(current_dir, "../../../data/processed/省级领导干部任期追踪报告_处理后.xlsx"))
base_panel = pd.read_csv(os.path.abspath(os.path.join(current_dir, "../../../data/processed/data_zxb.csv")))

df_links = pd.read_excel(LEADERSHIP_FILE, parse_dates=["current_wk_b", "current_wk_e"], engine='openpyxl')

df_links = df_links[df_links['current_province'] != df_links['pre_province']]

province_city_mapping_d = base_panel.groupby('province_d')['city_d'].unique().to_dict()
province_city_mapping_o = base_panel.groupby('province_o')['city_o'].unique().to_dict()

transfer_counter = {
    "transfer_pro_city": {},
    "transfer_pro_province": {},
    "transfer_pro_central": {}
}

for index, row in df_links.iterrows():
    current_province = str(row["current_province"]).strip()
    pre_from = str(row["pre_from"]).strip()
    current_year = int(row["current_year"])

    current_cities = province_city_mapping_d.get(current_province, [])

    if pre_from == "省":
        prev_province = str(row["pre_province"]).strip()
        prev_cities = province_city_mapping_o.get(prev_province, [])

        for current_city in current_cities:
            for prev_city in prev_cities:
                key = (current_city, prev_city, current_year)
                transfer_counter["transfer_pro_province"][key] = 1

    elif pre_from == "地市":
        prev_city = str(row["pre_city"]).strip()

        for current_city in current_cities:
            key = (current_city, prev_city, current_year)
            transfer_counter["transfer_pro_city"][key] = 1

    elif pre_from == "中央":
        prev_city = "北京市"

        for current_city in current_cities:
            key = (current_city, prev_city, current_year)
            transfer_counter["transfer_pro_central"][key] = 1

transfer_records = []
for typ in transfer_counter:
    for (city_d, city_o, year), value in transfer_counter[typ].items():
        transfer_records.append({
            "city_d": city_d,
            "city_o": city_o,
            "year": year,
            typ: value
        })
df_transfer = pd.DataFrame(transfer_records)

df_transfer_agg = df_transfer.groupby(['city_d', 'city_o', 'year'], as_index=False).agg(
    transfer_pro_city=('transfer_pro_city', 'max'),
    transfer_pro_province=('transfer_pro_province', 'max'),
    transfer_pro_central=('transfer_pro_central', 'max')
)

final_panel = base_panel.merge(
    df_transfer_agg,
    left_on=["city_d", "city_o", "year"],
    right_on=["city_d", "city_o", "year"],
    how="left"
).fillna({
    "transfer_pro_city": 0,
    "transfer_pro_province": 0,
    "transfer_pro_central": 0
})

key_vars = [
    "flow", "log_num", "log_flow", "log_amnt_per",
    "industry_structure_d", "Fiscal_autonomy_d", "population_log_d", "perGDP_log_d",
    "industry_structure_o", "Fiscal_autonomy_o", "population_log_o", "perGDP_log_o"
]

final_panel = final_panel.dropna(subset=key_vars)

output_file = os.path.abspath(os.path.join(current_dir, "../../../data/processed/data2_zxb.csv"))
final_panel.to_csv(output_file, encoding='utf-8-sig', index=False)