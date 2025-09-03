import pandas as pd
import numpy as np
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
df1 = pd.read_csv(os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "panel_with_controls.csv")))
df2 = pd.read_csv(os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "output.csv")))

data = pd.merge(df1, df2, on=['city_o', 'city_d', 'year'], how="left")

data['amount'] = data['amount'].fillna(0)
data['amount_time'] = data['amount_time'].fillna(0)

data['flow'] = np.where(data['amount'] == 0, 0, 1)

data['log_flow'] = np.log(data['amount'] + 1)

data['log_num'] = np.log(data['amount_time'] + 1)

data['amount_per_time'] = np.where(
    data['amount_time'] == 0,
    0,
    data['amount'] / data['amount_time']
)

data['log_amnt_per'] = np.log(data['amount_per_time'] + 1)

data.to_csv(os.path.abspath(os.path.join(current_dir, "..", "data", "processed", "data.csv")), encoding='utf-8-sig', index=False)