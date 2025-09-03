import pandas as pd
from datetime import datetime
import os

current_dir = os.path.dirname(os.path.abspath(__file__))

relative_path = os.path.join("../../../", "data", "processed", "领导干部任期追踪报告.xlsx")

file_path = os.path.abspath(os.path.join(current_dir, relative_path))
df = pd.read_excel(file_path)

df['current_city'] = df['current_city'].str.replace('地区', '市')
df['pre_city'] = df['pre_city'].str.replace('地区', '市')

def process_year_split(row):
    start_str = row['current_wk_b']
    end_str = row['current_wk_e']
    start_date = datetime.strptime(start_str, "%Y-%m")
    end_date = datetime.strptime(end_str, "%Y-%m")
    start_year = start_date.year
    start_month = start_date.month
    end_year = end_date.year
    end_month = end_date.month
    
    years = []
    if start_year == end_year:
        months = end_month - start_month + 1
        if months > 6:
            years.append(start_year)
    else:
        start_months = 12 - start_month + 1
        if start_months > 6:
            years.append(start_year)
        for y in range(start_year + 1, end_year):
            years.append(y)
        end_months = end_month
        if end_months > 6:
            years.append(end_year)
    
    new_rows = []
    for year in years:
        new_row = row.copy()
        new_row['current_year'] = year
        new_rows.append(new_row)
    return new_rows

all_rows = []
for idx, row in df.iterrows():
    all_rows.extend(process_year_split(row))

result_df = pd.DataFrame(all_rows)

original_cols = df.columns.tolist()
result_df = result_df[original_cols + ['current_year']]

current_dir = os.path.dirname(os.path.abspath(__file__))
output_dir = os.path.join("../../../", "data", "processed")
os.makedirs(os.path.abspath(os.path.join(current_dir, output_dir)), exist_ok=True)
output_file = os.path.abspath(os.path.join(current_dir, output_dir, "领导干部任期追踪报告_处理后.xlsx"))

result_df.to_excel(output_file, index=False)
print(f"处理完成，结果已保存")