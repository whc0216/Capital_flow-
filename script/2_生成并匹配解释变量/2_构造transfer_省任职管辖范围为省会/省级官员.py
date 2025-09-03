import pandas as pd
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
base_panel = pd.read_csv(os.path.abspath(os.path.join(current_dir, "../../../data/processed/data.csv")))

df_links = pd.read_excel(LEADERSHIP_FILE, parse_dates=["current_wk_b", "current_wk_e"], engine='openpyxl')

transfer_counter = {
    "transfer_pro_city": {},
    "transfer_pro_province": {},
    "transfer_pro_central": {}
}

for index, row in df_links.iterrows():
    current_province = str(row["current_province"]).strip()
    current_capital = PROVINCE_CAPITAL.get(current_province, "未知省会")

    pre_from = str(row["pre_from"]).strip()
    current_year = int(row["current_year"])
    current_position = str(row["current_position"]).strip()

    transfer_type = None
    prev_city = ""
    if pre_from == "地市":
        transfer_type = "transfer_pro_city"
        prev_city = str(row["pre_city"]).strip()
    elif pre_from == "省":
        transfer_type = "transfer_pro_province"
        prev_province = str(row["pre_province"]).strip()
        prev_city = PROVINCE_CAPITAL.get(prev_province, "未知省会")
    elif pre_from == "中央":
        transfer_type = "transfer_pro_central"
        prev_city = "北京市"
    else:
        continue

    is_governor = 1 if "省长" in current_position else 0
    is_secretary = 1 if "书记" in current_position else 0

    key = (current_capital, prev_city, current_year)
    if key not in transfer_counter[transfer_type]:
        transfer_counter[transfer_type][key] = {"省长": 0, "书记": 0}
    if is_governor:
        transfer_counter[transfer_type][key]["省长"] = 1
    if is_secretary:
        transfer_counter[transfer_type][key]["书记"] = 1

transfer_records = []
for typ in transfer_counter:
    for (city_d, city_o, year), pos_dict in transfer_counter[typ].items():
        transfer_records.append({
            "city_d": city_d,
            "city_o": city_o,
            "year": year,
            typ: 1,
            f"{typ}_level": pos_dict["省长"] + pos_dict["书记"]
        })
df_transfer = pd.DataFrame(transfer_records)

df_transfer_agg = df_transfer.groupby(['city_d', 'city_o', 'year'], as_index=False).agg(
    transfer_pro_city=('transfer_pro_city', 'max'),
    transfer_pro_province=('transfer_pro_province', 'max'),
    transfer_pro_central=('transfer_pro_central', 'max'),
    transfer_pro_city_level=('transfer_pro_city_level', 'sum'),
    transfer_pro_province_level=('transfer_pro_province_level', 'sum'),
    transfer_pro_central_level=('transfer_pro_central_level', 'sum')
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

output_file = os.path.abspath(os.path.join(current_dir, "../../../data/processed/data2.csv"))
final_panel.to_csv(output_file, encoding='utf-8-sig', index=False)