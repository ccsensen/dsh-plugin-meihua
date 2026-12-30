"""Prototype timing copy from matched facts, without business guesses or advice."""
from datetime import datetime
from decimal import Decimal
from .assets import reading_copy

_COPY = reading_copy("timing")

ROLE={'use':('本卦','mainHexagram','推进初期'),'body_mutual':('互卦','nuclearHexagram','推进中'),
      'use_mutual':('互卦','nuclearHexagram','推进中'),'changed':('变卦','changedHexagram','后续')}
_RELATIONS = ("用生体", "比和", "体克用", "体生用", "用克体")
EVENTS={key: _COPY["events"][key] for key in _RELATIONS}
RELATION_WORDS=_COPY["relationship"]
RELATION_NOUNS=_COPY["factors"]

def leading_signal(candidate):
    contributions={r['stage']:abs(Decimal(r['contribution'])) for r in candidate['score_audit']['components']}
    return max(candidate['matched_signals'],key=lambda s:contributions[s['stage']])

def salience(candidate):
    return sum(abs(Decimal(row['contribution'])) for row in candidate['score_audit']['components'])

def contribution(candidate,signal):
    return abs(Decimal(next(row['contribution'] for row in candidate['score_audit']['components'] if row['stage']==signal['stage'])))

def relation_fact(chart,signal):
    body=chart['bodyTrigram'];actor=signal['trigram']+signal['element']
    body_name='体卦'+body['name']+body['element']
    relation=signal['relation']
    if relation=='用生体':return actor+'生'+body_name
    if relation=='用克体':return actor+'克'+body_name
    if relation=='体生用':return body_name+'生'+actor
    if relation=='体克用':return body_name+'克'+actor
    return actor+'与'+body_name+'比和'

def season_fact(chart,candidate,signal):
    actor=signal['element'];body=chart['bodyTrigram']['element']
    actor_state=signal['seasonal_state'];body_state=candidate['future_body_state']
    return actor+actor_state if actor==body else actor+actor_state+'、'+body+body_state

def effect_reading(chart,candidate,signal):
    """Explain direction and ability to bear it, rather than strength alone."""
    relation=signal['relation'];strong=signal['seasonal_state'] in {'旺','相'}
    body=candidate['future_body_state'];body_strong=body in {'旺','相'};body_weak=body in {'囚','死'}
    if relation=='用生体':
        if strong and body_strong:return _COPY["support_strong"]
        if strong:return _COPY["support_carry"]+(_COPY["support_carry_2"] if body_weak else _COPY["support_carry_3"])
        if body_strong:return _COPY["support_limited"]+('一般' if signal['seasonal_state']=='休' else '偏弱')+_COPY["support_limited_2"]
        return _COPY["support_weak"]+('一般' if signal['seasonal_state']=='休' else '有限')+'，'+(_COPY["support_weak_2"] if body_weak else _COPY["support_weak_3"])+_COPY["support_weak_4"]
    if relation=='比和':
        if not strong:return _COPY["harmony_weak"]+(_COPY["harmony_weak_2"] if body=='休' else _COPY["harmony_weak_3"])+_COPY["harmony_weak_4"]
        original=chart['bodyUseRelation']['relation']
        if signal['stage']=='changed' and original in {'用克体','体生用'}:
            previous='牵制' if original=='用克体' else '消耗'
            return _COPY["harmony_recovery"].format(previous)
        return _COPY["harmony_strong"]
    if relation=='体生用':
        if strong:
            if body_weak:return _COPY["drain_weak"]
            if body_strong:return _COPY["drain_strong"]
            return _COPY["drain_neutral"]
        if body_strong:return _COPY["drain_limited"]+(_COPY["drain_limited_2"] if signal['seasonal_state']=='休' else _COPY["drain_limited_3"])
        return '消耗'+(_COPY["drain_capacity"] if signal['seasonal_state']=='休' else _COPY["drain_capacity_2"])+_COPY["drain_capacity_3"]
    if relation=='用克体':
        if strong:
            if body_weak:return _COPY["pressure_weak"]
            if body_strong:return _COPY["pressure_strong"]
            return _COPY["pressure_neutral"]
        if body_strong:return _COPY["pressure_limited"]+(_COPY["pressure_limited_2"] if signal['seasonal_state']=='休' else _COPY["pressure_limited_3"])
        return _COPY["pressure_capacity"]+('一般' if signal['seasonal_state']=='休' else _COPY["pressure_capacity_2"])+'，但'+(_COPY["pressure_capacity_3"] if body_weak else _COPY["pressure_capacity_4"])+_COPY["pressure_capacity_5"]
    if relation=='体克用':
        strength=Decimal(next(row['strength'] for row in candidate['score_audit']['components'] if row['stage']==signal['stage']))
        if strength<Decimal('.35'):return _COPY["control_low"]
        if body_weak:return _COPY["control_weak"]
        if strength>=Decimal('.6'):return _COPY["control_high"]
        return _COPY["control_partial"]
    raise ValueError('未知生克关系：'+relation)

def event_reading(candidate,signal):
    relation=signal['relation'];strong=signal['seasonal_state'] in {'旺','相'}
    body_strong=candidate['future_body_state'] in {'旺','相'}
    body_weak=candidate['future_body_state'] in {'囚','死'}
    if relation=='体克用':
        strength=Decimal(next(row['strength'] for row in candidate['score_audit']['components'] if row['stage']==signal['stage']))
        if strength<Decimal('.35') or body_weak:return _COPY["effort_low"]
        if strength<Decimal('.6'):return _COPY["effort_unstable"]
    elif relation=='用生体':
        if not strong:return _COPY["help_limited"]
        if body_weak:return _COPY["help_weak"]
    elif relation=='比和' and not strong:return _COPY["unstable"]
    elif relation=='用克体':
        if strong and body_strong:return _COPY["stalemate"]
        if not strong and body_strong:return _COPY["leeway"] if signal['seasonal_state']=='休' else _COPY["leeway_2"]
    elif relation=='体生用':
        if strong and body_weak:return _COPY["expense"]
        if not strong and body_strong:return _COPY["low_expense"]
    return EVENTS[relation]

def signal_reading(chart,candidate,signal):
    role,key,_=ROLE[signal['stage']]
    return f"{role}{chart[key]['name']}中，{relation_fact(chart,signal)}；此时{season_fact(chart,candidate,signal)}，"+effect_reading(chart,candidate,signal)

def representative_signals(candidates):
    """Keep the strongest occurrence of each relation, including adverse ones."""
    selected={}
    for candidate in candidates:
        for signal in candidate['matched_signals']:
            previous=selected.get(signal['relation'])
            if previous is None or contribution(candidate,signal)>contribution(*previous):
                selected[signal['relation']]=(candidate,signal)
    return sorted(selected.values(),key=lambda pair:pair[0].get('start',''))

def point_copy(chart,candidate):
    signal=leading_signal(candidate)
    event=event_reading(candidate,signal)
    readings=representative_signals([candidate])
    explanation=''.join(signal_reading(chart,row,item) for row,item in readings)
    kinds={s['kind'] for s in candidate['matched_signals']}
    if 'support' in kinds and kinds&{'constraint','consumption'}:
        event=_COPY["signal"]+('阻力' if 'constraint' in kinds else '消耗')+'并存'
    elif kinds=={'constraint','consumption'}:event=_COPY["signal_2"]
    return {'possible_event':event,'explanation':explanation}

def window_facts(candidates,scoring):
    """Summarize the exact scored overlaps, without rescoring or choosing peaks."""
    totals={key:Decimal(0) for key in _RELATIONS};body=Decimal(0);duration=Decimal(0)
    for part in scoring['audit']['components']:
        start=datetime.fromisoformat(part['start']);end=datetime.fromisoformat(part['end_exclusive'])
        matches=[row for row in candidates if row['scale']=='month' and row['branch']==part['branch']
                 and datetime.fromisoformat(row['start'])<=start
                 and datetime.fromisoformat(row['end_exclusive'])>=end]
        if len(matches)!=1:raise ValueError('窗口评分与候选时段无法一一对应')
        candidate=matches[0];seconds=Decimal(part['weight_seconds'])
        duration+=seconds;body+=Decimal(candidate['score_audit']['body_adjustment'])*seconds
        for item in candidate['score_audit']['components']:
            totals[item['relation']]+=Decimal(item['contribution'])*seconds
    if not duration:return None
    if duration!=Decimal(scoring['audit']['matched_seconds']):raise ValueError('窗口汇总时长与评分时长不一致')
    relations={key:value/duration for key,value in totals.items() if value}
    return {'relations':relations,'body_adjustment':body/duration,
            'support':sum((value for value in relations.values() if value>0),Decimal(0)),
            'adverse':-sum((value for value in relations.values() if value<0),Decimal(0)),
            'score':scoring['score'],'grade':scoring['grade']}

def window_judgement(candidates,scoring):
    facts=window_facts(candidates,scoring)
    relations=facts['relations'];positive={key:value for key,value in relations.items() if value>0}
    negative={key:-value for key,value in relations.items() if value<0}
    support_words={'用生体':_COPY["support_weak"],'比和':_COPY["window_mixed"],'体克用':_COPY["window_mixed_2"]}
    main_positive=max(positive,key=positive.get) if positive else None
    main_negative=max(negative,key=negative.get) if negative else None
    grade=facts['grade'];limited=grade in {'中','较低'}
    if positive and negative:
        pressure=_COPY["window_mixed_3"] if len(negative)>1 else _COPY["window_mixed_4"] if main_negative=='用克体' else _COPY["window_mixed_5"]
        intro=support_words[main_positive]+'与'+pressure+'并存'
        if facts['support']>facts['adverse']:intro+=_COPY["window_mixed_6"]
        elif facts['support']<facts['adverse']:intro+=_COPY["window_mixed_7"]
        else:intro+=_COPY["window_mixed_8"]
        event=_COPY["window_mixed_9"] if grade=='较低' else _COPY["window_mixed_10"] if grade=='中' else _COPY["window_mixed_11"]
    elif positive:
        intro={'用生体':_COPY["window_support"],'比和':_COPY["window_support_2"],
               '体克用':_COPY["window_support_3"]}[main_positive]
        event=({'用生体':_COPY["window_support_4"],'比和':_COPY["window_support_5"],'体克用':_COPY["window_support_6"]}
               if limited else {'用生体':_COPY["window_support_7"],'比和':_COPY["window_support_8"],'体克用':_COPY["window_support_9"]})[main_positive]
    else:
        if len(negative)>1:
            intro=_COPY["window_risk"]
            if negative['用克体']>negative['体生用']:intro+=_COPY["window_risk_2"]
            elif negative['用克体']<negative['体生用']:intro+=_COPY["window_risk_3"]
            else:intro+=_COPY["window_risk_4"]
            event=_COPY["window_risk_5"]
        elif main_negative=='用克体':
            intro=_COPY["window_risk_6"]
            event=_COPY["window_risk_7"] if grade=='较低' else _COPY["window_risk_8"]
        else:
            intro=_COPY["window_risk_9"]
            event=_COPY["window_risk_10"] if grade=='较低' else _COPY["window_risk_11"]
    body=_COPY["window_body"] if facts['body_adjustment']>0 else _COPY["window_body_2"] if facts['body_adjustment']<0 else _COPY["window_body_3"]
    conclusion={'高':_COPY["window_conclusion"],'较高':_COPY["window_conclusion_2"],
                '中':_COPY["window_conclusion_3"],'较低':_COPY["window_conclusion_4"]}[grade]
    return {'possible_event':event,'explanation':intro+'，'+body+'，'+conclusion+'。'}

def window_copy(chart,candidates,scoring):
    if not candidates:
        return {'description':_COPY["window_outlook"],'possible_event':_COPY["window_outlook_2"],
                'explanation':_COPY["window_outlook_3"]}
    kinds={s['kind'] for c in candidates for s in c['matched_signals']}
    strongest=max(candidates,key=salience)
    if 'support' in kinds and kinds&{'constraint','consumption'}:
        negative='阻力' if 'constraint' in kinds else _COPY["window_outlook_4"]
        description=_COPY["window_outlook_5"].format(negative)
    else:
        # Keep the card scope, removing the duplicated improvement clause.
        description=EVENTS[leading_signal(strongest)['relation']]+'，'+(_COPY["window_outlook_6"] if 'support' in kinds else _COPY["window_outlook_7"])
        if leading_signal(strongest)['relation']=='比和':description=_COPY["window_outlook_8"]
    return {'description':description,**window_judgement(candidates,scoring)}

def important_points(chart,months,limit=4):
    """Retain salient support and adverse periods, deduplicating yearly repeats."""
    unique={}
    for candidate in months:
        # Later years repeat the same branch pattern and score; show its next occurrence.
        unique.setdefault(candidate['branch'],candidate)
    pool=list(unique.values());selected=[]
    for kind in ['support','adverse']:
        eligible=[c for c in pool if any((s['kind']=='support') if kind=='support' else (s['kind'] in {'constraint','consumption'}) for s in c['matched_signals'])]
        if eligible:
            best=max(eligible,key=salience)
            if best not in selected:selected.append(best)
    for candidate in sorted(pool,key=lambda c:(-salience(c),c['start'])):
        if len(selected)>=limit:break
        if candidate not in selected:selected.append(candidate)
    result=[]
    for candidate in sorted(selected,key=lambda c:c['start']):
        a=candidate['start_date'];b=candidate['end_date']
        result.append({**candidate,'label':f'{a} ～ {b}',**point_copy(chart,candidate)})
    return result

def timing_basis(chart):
    rows={r['stage']:r for r in chart['interactionReadings']}
    moving=chart['movingLine'];before=chart['mainHexagram']['code'][moving-1]
    change='阳转阴' if before=='1' else '阴转阳'
    use=chart['useTrigram'];changed=chart['changedUseTrigram'];body=chart['bodyTrigram']
    mutual=list(dict.fromkeys(RELATION_NOUNS[rows[s]['relation']] for s in ['body_mutual','use_mutual']))
    elements=[]
    for stage,key in [('use','useTrigram'),('body_mutual','bodyMutualTrigram'),('use_mutual','useMutualTrigram'),('changed','changedUseTrigram')]:
        item=f"{chart[key]['name']}{chart[key]['element']}对应{RELATION_NOUNS[rows[stage]['relation']]}"
        if item not in elements:elements.append(item)
    return [
        {'title':'动爻','description':_COPY["moving_line"].format(moving, change, use['name'], use['element'], changed['name'], changed['element'], RELATION_WORDS[rows['use']['relation']], RELATION_WORDS[rows['changed']['relation']]),'source_ids':['mh:moving_line','mh:timing_order']},
        {'title':_COPY["evolution"],'description':_COPY["evolution_2"].format(chart['mainHexagram']['name'], RELATION_NOUNS[rows['use']['relation']], chart['nuclearHexagram']['name'], '和'.join(mutual), chart['changedHexagram']['name'], RELATION_NOUNS[rows['changed']['relation']]),'source_ids':['mh:timing_order','mh:evolution']},
        {'title':_COPY["elements"],'description':_COPY["elements_2"].format(body['name'], body['element'], '、'.join(elements)),'source_ids':['mh:relation','mh:season']}]
