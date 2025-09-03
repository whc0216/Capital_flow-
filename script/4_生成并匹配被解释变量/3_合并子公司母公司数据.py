import pandas as pd
import os

current_dir = os.path.dirname(os.path.abspath(__file__))

df_sh = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "sh.csv")),
    low_memory=False,
    usecols=['id','reg_ammount_branch', 'category_sh','category_branch', 'year', 'city_sh', 'county_sh','county_type']  # 仅保留需要的列
).rename(columns={'county_type': 'county_type_sh'})

#df_sh = df_sh[df_sh['year'].between(2000,2013)]
#df_sh['amount'] = df_sh['amount'].abs()
print("sh数据中reg_ammount_branch的总和:", df_sh['reg_ammount_branch'].sum())

df_branch = pd.read_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "branch.csv")),
    low_memory=False,
    usecols=['id', 'city_branch', 'county_branch','county_type']
).rename(columns={'county_type': 'county_type_branch'})

#df_branch = df_branch[df_branch['year'].between(2000,2013)]
#df_branch['amount'].sum()

# ----------------------
# 基于id合并（无同名列冲突）
# ----------------------
merged_data = pd.merge(
    df_sh,
    df_branch,
    on='id',
    how='left'
)

#merged_data = merged_data[merged_data['year'].between(2000,2013)]

fill_mask_sh = (merged_data['city_sh'].notna()) & (merged_data['county_sh'].isna())
merged_data.loc[fill_mask_sh, 'county_type_sh'] = 'City-all'

fill_mask_branch = (merged_data['city_branch'].notna()) & (merged_data['county_branch'].isna())
merged_data.loc[fill_mask_branch, 'county_type_branch'] = 'City-all'

merged_data.to_csv(
    os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "merged_result.csv")),
    encoding='utf-8',
    index=False
)
