import pandas as pd
import numpy as np
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
file_path = os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "merged_result.csv"))
df = pd.read_csv(file_path, encoding='utf-8-sig')

#df = df[df['year'].between(2000, 2013)]

df['reg_ammount_branch'] = df['reg_ammount_branch'].fillna(0)
df['city_sh'].isnull().sum()

df['reg_ammount_branch'] = df['reg_ammount_branch'].abs()

df = df[(df['city_sh'].notnull()) &(df['city_branch'].notnull())]

grouped = df.groupby(['year', 'city_sh', 'city_branch']).agg(
    amount=('reg_ammount_branch', 'sum'),
    amount_time=('reg_ammount_branch', 'count')
).reset_index()

grouped.rename(columns={'city_sh': 'city_o', 'city_branch': 'city_d'}, inplace=True)

output_path = os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "output.csv"))
grouped.to_csv(output_path, index=False, encoding='utf-8-sig')
