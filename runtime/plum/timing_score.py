"""Internal support score used only to derive timing grades, never probabilities."""
from datetime import datetime, timezone
from decimal import Decimal,ROUND_HALF_UP
from functools import lru_cache
import json
from pathlib import Path
from .assets import asset

ROOT=Path(__file__).resolve().parent

@lru_cache(maxsize=1)
def policy():
    return json.loads(asset(ROOT/'library/timing-score-v1.json').read_text())

def rounded(value):
    return int(min(Decimal(100),max(Decimal(0),Decimal(value))).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

def grade(score):
    if score is None:return None
    return next(row['label'] for row in policy()['grades'] if score>=row['minimum'])

def score_signals(body_state,matched):
    """Input contains only signals with an explicit time match, once per stage."""
    p=policy()
    if not matched:
        return {'score':None,'grade':None,'audit':{'version':p['version'],'status':'no_time_match','components':[]}}
    if len({s['stage'] for s in matched})!=len(matched):raise ValueError('同一阶段不可重复计分')
    body_strength=Decimal(p['state_strengths'][body_state]);components=[];total=Decimal(p['base_score'])
    for signal in matched:
        relation=signal['relation'];other_strength=Decimal(p['state_strengths'][signal['seasonal_state']])
        strength=(body_strength+1-other_strength)/2 if relation=='体克用' else other_strength
        weight=Decimal(p['stage_weights'][signal['stage']]);base=Decimal(p['relation_points'][relation])
        contribution=base*strength*weight;total+=contribution
        components.append({'stage':signal['stage'],'relation':relation,'other_state':signal['seasonal_state'],
            'base_points':int(base),'stage_weight':str(weight),'strength':str(strength),'contribution':str(contribution),
            'strength_rule':'relative_body_other' if relation=='体克用' else 'other_state'})
    adjustment=p['body_adjustments'][body_state];total+=adjustment
    value=rounded(total)
    return {'score':value,'grade':grade(value),'audit':{'version':p['version'],'status':'scored',
        'base_score':p['base_score'],'body_state':body_state,'body_adjustment':adjustment,
        'components':components,'unrounded_score':str(total),'score':value,'grade':grade(value)}}

def window_score(candidates,start,end):
    """Use every monthly candidate and exact overlap, never day/month totals."""
    numerator=Decimal(0);duration=Decimal(0);parts=[]
    for item in candidates:
        if item['scale']!='month' or item.get('score') is None:continue
        left=max(start,datetime.fromisoformat(item['start']))
        right=min(end,datetime.fromisoformat(item['end_exclusive']))
        if right<=left:continue
        delta=right.astimezone(timezone.utc)-left.astimezone(timezone.utc)
        seconds=Decimal(delta.days*86400+delta.seconds)+Decimal(delta.microseconds)/1000000
        numerator+=Decimal(item['score'])*seconds;duration+=seconds
        parts.append({'start':left.isoformat(),'end_exclusive':right.isoformat(),
                      'branch':item['branch'],'score':item['score'],'weight_seconds':str(seconds),'kind':item['kind']})
    value=rounded(numerator/duration) if duration else None
    return {'score':value,'grade':grade(value),'audit':{'version':policy()['version'],
        'status':'scored' if duration else 'no_monthly_match','aggregation':'overlap_duration_weighted_monthly_only',
        'components':parts,'matched_seconds':str(duration),
        'unrounded_score':str(numerator/duration) if duration else None,'score':value,'grade':grade(value)}}
