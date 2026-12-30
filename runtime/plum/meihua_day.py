"""Optional cast-day evidence. Never change the stored month or recast a chart."""
from __future__ import annotations

from .assets import load_json

_TIMING = load_json("annotations/timing.json")
_BRANCH_ELEMENT = dict(zip("子丑寅卯辰巳午未申酉戌亥", "水土木木土火火土金金土水"))
_GENERATES = dict(zip("木火土金水", "火土金水木"))
_CONTROLS = dict(zip("木火土金水", "土金水木火"))
_ROLES = (
    ("body", "体卦", "bodyTrigram", "body"),
    ("use", "用卦", "useTrigram", "use"),
    ("body_mutual", "体互", "bodyMutualTrigram", "bodyMutual"),
    ("use_mutual", "用互", "useMutualTrigram", "useMutual"),
    ("changed", "变用卦", "changedUseTrigram", "changed"),
)


def day_relation(day, element):
    if day == element:
        return "比和", "同类帮扶"
    if _GENERATES[day] == element:
        return "日生卦", "得日生扶"
    if _CONTROLS[day] == element:
        return "日克卦", "受日制约"
    if _GENERATES[element] == day:
        return "卦生日", "向外泄力"
    return "卦克日", "制日需耗力"


def analyze(chart):
    branch = ((chart.get("ganZhiTime") or {}).get("day") or {}).get("zhi")
    day = _BRANCH_ELEMENT.get(branch)
    month = chart.get("seasonalState") or {}
    if not day or not month.get("monthBranch") or any(
        (chart.get(key) or {}).get("element") not in _GENERATES
        or not chart[key].get("name") or not month.get(state) for _, _, key, state in _ROLES
    ):
        return {"available": False, "scope": "原盘日支、卦位或月令不全，无法合参，不用当前日期补算。"}

    direct = {item["stage"]: item["relation"] for item in chart.get("interactionReadings", [])}
    trends = {item["via"]: item["effects"] for item in (chart.get("indirectAnalysis") or {}).get("trends", [])}
    rows = []
    for stage, label, key, state in _ROLES:
        trigram = chart[key]
        element = trigram["element"]
        relation, effect = day_relation(day, element)
        summary = f"{label}{trigram['name']}{element}月令为{month[state]}，{branch}日属{day}，{relation}（{effect}）"
        if stage in direct:
            summary += "，与原体为" + direct[stage]
        if stage in trends:
            summary += "，间接作用可能有" + "、".join(trends[stage])
        rows.append(dict(stage=stage, label=label, name=trigram["name"], element=element,
                         monthState=month[state], dayRelation=relation, effect=effect,
                         direct=direct.get(stage), indirectEffects=trends.get(stage, []), summary=summary))
    return {"available": True, "dayBranch": branch, "dayElement": day,
            "monthBranch": month["monthBranch"], "rows": rows,
            "scope": _TIMING["day_scope"]}
