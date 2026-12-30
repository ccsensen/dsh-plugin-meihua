"""Format the prototype's month label and lunar subline; never alter timing."""
from bisect import bisect_right
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
from .assets import asset

ROOT=Path(__file__).resolve().parent

@lru_cache(maxsize=1)
def lunar_months():
    table=json.loads(asset(ROOT/'library/lunar-months.json').read_text())
    return table,[row['start'] for row in table['months']]

def lunar_at(value):
    asset,starts=lunar_months()
    if not asset['start']<=value<asset['end_exclusive']:raise ValueError('日期超出已保存农历范围')
    return asset['months'][bisect_right(starts,value)-1]

def month_labels(start,end):
    a=date.fromisoformat(start);b=date.fromisoformat(end)
    if b<a:raise ValueError('时间点结束早于开始')
    if a.year==b.year:
        label=f'{a.year}年{a.month}月' if a.month==b.month else f'{a.year}年{a.month}–{b.month}月'
    else:label=f'{a.year}年{a.month}月–{b.year}年{b.month}月'
    x=lunar_at(start);y=lunar_at(end)
    if x['year']==y['year']:
        lunar=x['month_name'] if x['month']==y['month'] else x['month_name'][:-1]+'–'+y['month_name']
    else:lunar=f"{x['year']}年{x['month_name']}–{y['year']}年{y['month_name']}"
    return {'label':label,'lunar_label':'（农历'+lunar+'）'}
