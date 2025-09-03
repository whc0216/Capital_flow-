import pandas as pd
import re
from datetime import datetime
import os

class CareerTracker:
    def __init__(self, bio_path):
        self.bio = pd.read_excel(
            bio_path,
            dtype={'id': str},
            parse_dates=['wk_b', 'wk_e'],
            date_format='%Y-%m'
        ).rename(columns={'localKey2': 'city'})

        self.bio['From'] = self.bio.apply(self._calculate_from, axis=1)

        self.bio['wk_b'] = pd.to_datetime(self.bio['wk_b'], errors='coerce')
        self.bio['wk_e'] = pd.to_datetime(self.bio['wk_e'], errors='coerce')

        
        self._validate_data()
        self._preprocess()
        print(f"有效记录处理完成，共{len(self.processed_data)}条")

    def _clean_ranks(self, df):
        rank_mapping = {
            r'正市[厅局]+级': '正市/厅/局级',
            r'副市[厅局]+级': '副市/厅/局级',
            r'正省级': '正省/部级',
            r'正市厅局级': '正市/厅/局级'
        }
        for pattern, repl in rank_mapping.items():
            df['rank'] = df['rank'].str.replace(pattern, repl, regex=True)
        return df

    def _calculate_from(self, row):
        if pd.notna(row['localKey1']) and str(row['localKey1']).strip() == '中央':
            return '中央'
        if pd.notna(row['localKey3']) and str(row['localKey3']).strip() != '':
            return '地市'
        if pd.notna(row['city']) and str(row['city']).strip() != '':
            return '地市'
        if pd.notna(row['localKey1']) and str(row['localKey1']).strip() != '':
            return '省'
        return '未知'

    def _validate_data(self):
        required_cols = ['id', 'records', 'wk_b', 'wk_e', 'city', 'rank', 'localKey1', 'From']
        missing = [col for col in required_cols if col not in self.bio.columns]
        if missing:
            raise KeyError(f"缺失必要字段: {', '.join(missing)}")

    def _preprocess(self):
        df = self.bio.copy()
        df = self._clean_data(df)
        df = self._filter_records(df)
        df = self._deduplicate_records(df)
        self.processed_data = self._merge_terms(df)

    def _clean_data(self, df):
        df['records'] = df['records'].str.replace(
            r'代理市长|代市长', '市长', regex=True, case=False
        ).str.replace(r'；+', '；', regex=True).fillna('')
        return df

    def _filter_records(self, df):
        df['rank'] = df['rank'].str.replace('正市厅局级', '正市/厅/局级')
        valid_ranks = ['正市/厅/局级', '副省/部级', '副市/厅/局级']
        return df[df['rank'].isin(valid_ranks)].copy()

    def _deduplicate_records(self, df):
        return df.drop_duplicates(subset=['id', 'records', 'wk_b', 'wk_e', 'city'])

    def _merge_terms(self, df):
        df = df.sort_values(['id', 'wk_b'])
        df['is_target'] = df['records'].str.contains(r'市长|市委书记')
        merged = []
        current = None
        
        for _, row in df.iterrows():
            if not row['is_target'] or pd.isna(row['wk_b']) or pd.isna(row['wk_e']):
                if current is not None:
                    merged.append(current)
                    current = None
                merged.append(row)
                continue
            
            core_pos = '市委书记' if '市委书记' in row['records'] else '市长' if '市长' in row['records'] else None
            if not core_pos:
                merged.append(row)
                continue
            
            if current is None:
                current = row.copy()
                current['core_pos'] = core_pos
                current['unique_records'] = {row['records']}
            else:
                same_person_city = (row['id'] == current['id']) and (row['city'] == current['city'])
                same_position = core_pos == current['core_pos']
                time_continuous = (row['wk_b'] - current['wk_e']).days <= 730
                
                if same_person_city and same_position and time_continuous:
                    current['wk_e'] = max(current['wk_e'], row['wk_e'])
                    current['unique_records'].add(row['records'])
                else:
                    current['records'] = '；'.join(sorted(current['unique_records']))
                    merged.append(current)
                    current = row.copy()
                    current['core_pos'] = core_pos
                    current['unique_records'] = {row['records']}
        
        if current is not None:
            current['records'] = '；'.join(sorted(current['unique_records']))
            merged.append(current)
        
        return pd.DataFrame(merged).drop(columns=['core_pos', 'unique_records']).sort_values(['id', 'wk_b'])

    def generate_report(self):
        sorted_df = self.processed_data.sort_values(['id', 'wk_b'])
        report_data = []
        exclude_pattern = re.compile(
            r'^(?:学习|培训|中青班|党校|学员)$',  
            re.IGNORECASE
        )
        
        for _, group in sorted_df.groupby('id'):
            group = group.reset_index(drop=True)  
            for pos, row in group.iterrows():  
                if not row['is_target']:
                    continue
                
                pre_row = None
                for shift in range(1, pos + 1):
                    candidate_pos = pos - shift
                    if candidate_pos < 0:
                        continue
                    candidate = group.iloc[candidate_pos]
                    if not exclude_pattern.fullmatch(candidate['records'].strip()):
                        pre_row = candidate
                        break

                entry = {
                    'id': row['id'],
                    'name': row.get('city_leader', ''), 
                    'current_position': self._detect_position(row['records']),
                    'current_city': row['city'],
                    'current_tenure': self._safe_format_dates(row['wk_b'], row['wk_e']),
                    'current_rank': row['rank'],
                    'current_wk_b': self._safe_format_date(row['wk_b']),
                    'current_wk_e': self._safe_format_date(row['wk_e']),
                    'current_province': row['localKey1'] if pd.notna(row['localKey1']) else '未知',
                }
                
                if pre_row is not None:
                    entry.update({
                        'pre_records': pre_row['records'],
                        'pre_tenure': self._safe_format_dates(pre_row['wk_b'], pre_row['wk_e']),
                        'pre_province': pre_row['localKey1'] if pd.notna(pre_row['localKey1']) else '未知',
                        'pre_city': pre_row['city'] if pd.notna(pre_row['city']) else '未知',
                        'pre_rank': pre_row['rank'] if pd.notna(pre_row['rank']) else '无',
                        'pre_wk_b': self._safe_format_date(pre_row['wk_b']),
                        'pre_wk_e': self._safe_format_date(pre_row['wk_e']),
                        'pre_from': pre_row['From']
                    })
                else:
                    entry.update({
                        'pre_records': '无',
                        'pre_tenure': '无',
                        'pre_province': '无',
                        'pre_city': '无',
                        'pre_rank': '无',
                        'pre_wk_b': '无',
                        'pre_wk_e': '无',
                        'pre_from': '无'
                    })
                
                report_data.append(entry)
        
        return pd.DataFrame(report_data)

    def _detect_position(self, record):
        if re.search(r'市委书记(?!副)', record) and '代理' not in record:
            return '市委书记'
        if re.search(r'(?<![副候选])市长(?!助理|秘书)', record):
            return '市长'
        return '其他'

    def _safe_format_date(self, dt):
        return dt.strftime('%Y-%m') if pd.notna(dt) else '未知'

    def _safe_format_dates(self, start, end):
        return f"{self._safe_format_date(start)} 至 {self._safe_format_date(end)}"


if __name__ == "__main__":
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))

        data_relative_path = os.path.join("../../../", "data", "raw", "a9_pref_crat_bio.xlsx")
        file_path = os.path.abspath(os.path.join(current_dir, data_relative_path))

        tracker = CareerTracker(file_path)
        report = tracker.generate_report()

        if not report.empty:
            valid_ranks = ['副省/部级', '正市/厅/局级']
            report = report[report['current_rank'].isin(valid_ranks)]

            valid_positions = ['市委书记', '市长']
            report = report[report['current_position'].isin(valid_positions)]

            report['current_wk_e_date'] = pd.to_datetime(report['current_wk_e'], errors='coerce')
            report = report[report['current_wk_e_date'] >= '2000-01-01'].drop(columns=['current_wk_e_date'])

            report = report[report['current_city'].notna() & (report['current_city'] != '')]

            output_dir = os.path.join("../../../", "data", "processed")
            os.makedirs(os.path.abspath(os.path.join(current_dir, output_dir)), exist_ok=True)

            output_file = os.path.abspath(os.path.join(current_dir, output_dir, "领导干部任期追踪报告.xlsx"))
            report.to_excel(output_file, index=False)

            print(f"报告生成完成，已保存至：{output_file}")
            print(f"共{len(report)}条符合条件的记录")
        else:
            print("未找到符合条件的数据")
    except Exception as e:
        print(f"程序出错：{str(e)}")