"""Meihua near-matter windows and supporting-element days."""

from copy import deepcopy
from plum.assets import load_json, reading_copy
import re
from datetime import timedelta

from plum.elements import BRANCHES, BRANCH_ELEMENT, ELEMENT_CONTROLS, ELEMENT_GENERATES

from plum.horary_clock import zone_for
from . import TimingInputError, candidate, day_window, enabled, ganzhi_date, validate_focus, source_references


_TIMING = load_json("annotations/timing.json")
_COPY = reading_copy("scale")
HORIZON_DAYS = 14
MAX_ROWS = 8
FOCUS_OPTIONS = ("婚姻",)
DEFAULT_FOCUS = ("体用",)
ORDINARY_WINDOW_DAYS = 3
PLATFORM_BASIS = "平台约定，未见出处"


def _supporting_days(chart, cast_at, cast_day):
    body = chart["bodyTrigram"]["element"]
    stages = (
        ("useTrigram", "本用"), ("bodyMutualTrigram", "体互"),
        ("useMutualTrigram", "用互"), ("changedUseTrigram", "变用"),
    )
    cast_branch = BRANCHES.index(chart["ganZhiTime"]["day"]["zhi"])
    for offset in range(ORDINARY_WINDOW_DAYS + 1, HORIZON_DAYS + 1):
        branch = BRANCHES[(cast_branch + offset) % len(BRANCHES)]
        element = BRANCH_ELEMENT[branch]
        if ELEMENT_GENERATES[element] == body:
            relation, rule = "生体", "supporting_element_day"
        elif ELEMENT_CONTROLS[element] == body:
            relation, rule = "克体", "controlling_element_day"
        elif element == body:
            relation, rule = "比和", "matching_element_day"
        else:
            continue
        matches = [label for key, label in stages if chart[key]["element"] == element]
        start, end = day_window(cast_day + timedelta(days=offset), cast_at)
        basis = "e:31a60eeeea5515" if relation == "比和" else "e:ecccf20d8521f8"
        refs = source_references(basis, relation) + source_references(PLATFORM_BASIS, "起课后第4至14天筛支日")
        state = {"日支": branch, "日支五行": element, "体五行": body, "同气卦位": matches}
        yield candidate(
            rule_id=rule, source="五行逢日", kind="支日事实", scale="日",
            start=start.astimezone(cast_at.tzinfo), end=end.astimezone(cast_at.tzinfo),
            condition=_COPY["supporting_day"].format(branch, element, body, relation, '、'.join(matches) or '无')
                      + refs[0]["scope"],
            basis=basis, basis_level="原典", target=chart["bodyTrigram"]["name"], role="体",
            relation=relation, state=state, references=refs,
        )


def _whole_numbers(chart):
    parts = [(label + side, chart[key][field]) for label, key in (
        ("本", "mainHexagram"), ("互", "nuclearHexagram"), ("变", "changedHexagram"))
             for side, field in (("上", "upperTrigram"), ("下", "lowerTrigram"))]
    later = dict(zip("坎坤震巽乾兑艮离", (1, 2, 3, 4, 6, 7, 8, 9), strict=True))
    variants = []
    for method in ("先天卦序", "后天九宫数"):
        components = [{"位置": label, "卦": t["name"],
                       "数": t["number"] if method == "先天卦序" else later[t["name"]]} for label, t in parts]
        variants.append({"口径": method, "构成": components, "合计": sum(p["数"] for p in components)})
    return {"relation": "全卦数", "variants": variants,
            "references": source_references("K1-065", "器物占") + source_references("K1-067", "迟速")
            + deepcopy(_TIMING["whole_references"])}


def validate_whole_number(raw):
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != {"matter_type", "quote"}:
        raise TimingInputError("全卦数取期须提供 matter_type 和 quote")
    if raw["matter_type"] not in ("屋宅寿期", "器物寿期", "一般事项"):
        raise TimingInputError("全卦数事项类型不合法")
    quote = raw["quote"]
    if not isinstance(quote, str) or not 2 <= len(quote.strip()) <= 120:
        raise TimingInputError("全卦数取期须摘录 2 至 120 字的用户原话")
    return {"matter_type": raw["matter_type"], "quote": quote.strip()}


def requested_units(quote):
    units = set(re.findall(r"(?:按|以|用)(年|月|日|天)(?=来?算|来?计|取期|取应|推算|推应|为单位|作单位|为尺度|刻期|[，。？！,!?]|$)", quote))
    units.update(re.findall(r"(年|月|日|天)为单位", quote))
    return {"日" if u == "天" else u for u in units}


def _usual_units(quote):
    cycles = re.findall(r"(?:周期(?:为|是|约)?|通常(?:需要|需|耗时)?|一般需要)(?:约)?(?:几|数|[一二两三四五六七八九十\d]+)个?([年月日天])", quote)
    return {"日" if c == "天" else c for c in cycles}


_UNCLEAR_SCALE = re.compile(
    r"不按|不要|不用|不以|别按|并非|还是|或者|不耐久|非长期|没有单位依据|[年月日天][或、/][年月日天]")
_DEVICE_LIFE = r"寿命|寿期|使用年限|(?:能|可以|可)(?:使)?用"
_SHORT_DURATION = r"几个月|数个?月|月余|[几数][天日]"
_DEVICE_DURATION = re.compile(
    rf"(?:{_DEVICE_LIFE})(?:多久|多长)?[\s，,？?：:]*"
    r"(?:通常|一般)?(?:大概|大约|约为|约)?(?:为|是|有|能用|可用)?\s*"
    rf"(?:{_SHORT_DURATION})(?![以之]?[内前后])")


def _device_units(quote):
    """Only a duration describing the object's life establishes a month/day scale."""
    if not re.search(rf"耐久|{_DEVICE_LIFE}", quote):
        return set()
    if re.search(r"不是|不问|别用|并不|不能用|不确定是|无须|无需", quote):
        return set()
    units = {"年"} if re.search(r"耐久|长期|多年|金石", quote) else set()
    if _DEVICE_DURATION.search(quote):
        # A second unit in the same question can contradict the first one.
        for duration in re.findall(rf"{_SHORT_DURATION}|[几数]年", quote):
            units.add("月" if "月" in duration else "年" if "年" in duration else "日")
    return units


def timing_restriction(question, timing=None):
    """These matters have no chart-derived date, even with an explicit unit."""
    timing = timing if isinstance(timing, dict) else {}
    text = question or ""
    if timing.get("schedule_type") == "official_release" or re.search(
            r"放榜|出分(?=了|时间|日期|[，。？！,!?]|$)|(?:官方|官网|考试|招考|成绩|录取|学校|教育局|统一)[^。！？\n]{0,24}(?:公布|发布|公示)"
            r"|(?:公布|发布|公示)[^。！？\n]{0,12}(?:成绩|录取结果|官方名单)", text):
        return "official_release"
    if (set(timing.get("focus") or ()) & {"婚姻", "marriage"}
            or re.search(r"婚姻|婚期|结婚|婚礼|婚嫁|成婚|嫁娶", text)):
        return "marriage"
    return None


def grounded_timing(timing, question=""):
    """Apply after validation and merging. Keep the invocation fingerprint unchanged."""
    whole = (timing or {}).get("whole_number") or {}
    quote = whole.get("quote", "")
    restriction = timing_restriction(question or quote, timing)
    if restriction == "official_release":
        timing = {**(timing or {}), "schedule_type": "official_release"}
    elif restriction == "marriage":
        timing = {**(timing or {}), "focus": ["婚姻"]}
    if whole.get("matter_type") == "一般事项":
        # A requested unit, deadline or the word "住宅" does not establish distance.
        hints = {("far" if u == "年" else "near") for u in _usual_units(quote)}
        if re.search(r"远期|远事|长期|长远", quote):
            hints.add("far")
        if re.search(r"近期|近事|短期|眼下", quote):
            hints.add("near")
        if len(hints) != 1 or timing.get("pace") not in hints:
            timing = {**timing, "pace": "unknown"}
    elif (whole.get("matter_type") == "器物寿期" and timing.get("pace", "unknown") == "unknown"
          and not restriction and not timing.get("stated_timeframe")
          and timing.get("schedule_type", "none") == "none" and not _UNCLEAR_SCALE.search(quote)):
        # A requested unit can veto a duration, but cannot establish one.
        units = _device_units(quote)
        if units in ({"月"}, {"日"}) and requested_units(quote) <= units:
            timing = {**timing, "pace": "near"}
    return timing


def _scale_basis(chart, timing, fact):
    """只给相对量级。问句期限不是全卦数的单位，九宫数仅用于对照。"""
    request = timing.get("whole_number") or {}
    quote = request.get("quote", "")
    matter = request.get("matter_type", "一般事项")
    pace = grounded_timing(timing)["pace"]
    result = {
        "matter_type": matter, "scene": (chart.get("sceneAnalysis") or {}).get("scene"),
        "pace": pace, "quote": quote or None, "unit": None, "reference": None,
        "status": "insufficient", "source_ids": ["K1-065", "K1-067"],
        "conditions": _TIMING["unit_conditions"],
    }
    # 明确的取法指令与普通时间词分开。遇到否定、混合单位或不明远近不作单选。
    units = requested_units(quote)
    reason = _COPY["missing_basis"]
    unit = None
    if timing.get("schedule_type") == "counterparty_decision":
        reason = _COPY["counterparty"]
    elif timing.get("stated_timeframe"):
        reason = _TIMING["existing_window"]
    elif re.search(r"婚姻|婚期|结婚|婚礼|坟墓|墓葬", quote + (chart.get("question") or "")):
        reason = _COPY["excluded_matter"]
    elif pace == "unknown":
        reason = _COPY["unknown_pace"]
    elif len(units) > 1 or _UNCLEAR_SCALE.search(quote):
        reason = _COPY["unclear_units"]
    elif matter == "屋宅寿期" and re.search(r"房屋|屋宅|房子|住宅|民宅", quote) and re.search(r"寿命|寿期|耐久|能住多久|能用多久", quote):
        unit, reason = "年", _TIMING["house_basis"]
    elif matter == "器物寿期":
        hints = _device_units(quote)
        if len(hints) == 1:
            unit = hints.pop()
            reason = {
                "年": _COPY["device_year"],
                "月": _COPY["device_month"],
                "日": _COPY["device_day"],
            }[unit]
        elif hints:
            reason = _COPY["multiple_units"]
    elif matter == "一般事项":
        # A stated or customary cycle is evidence. A deadline or a requested unit alone is not.
        scales = _usual_units(quote)
        if len(scales) == 1:
            unit, reason = scales.pop(), _COPY["usual_period"]
    if unit and units and unit not in units:
        reason, unit = _COPY["unit_conflict"], None
    elif unit and ((unit == "年") != (pace == "far")):
        reason, unit = _COPY["pace_conflict"], None
    result["reason"] = reason
    if unit:
        primary = fact["variants"][0]
        result.update(status="reference", unit=unit, reference={
            "method": primary["口径"], "value": primary["合计"], "unit": unit,
            "scope": _TIMING["relative_scope"],
        })
    return result


def derive(chart, cast_at, timing):
    if not enabled("meihua") or timing.get("schedule_type") == "official_release":
        return []
    if validate_focus("meihua", timing.get("focus")):
        return {"notes": [_TIMING["marriage"]]}
    if timing["pace"] == "far" or timing.get("whole_number"):
        try:
            fact = _whole_numbers(chart)
        except (KeyError, TypeError):
            return {"notes": [_COPY["incomplete_chart"]]}
        if not timing.get("whole_number"):
            return {"facts": [fact], "notes": [_TIMING["scale_note"]]}
        scale = _scale_basis(chart, timing, fact)
        fact["scale_basis"] = scale
        return {"facts": [fact], "notes": [_TIMING["whole_basis"], scale["reason"]]}
    if timing["pace"] != "near":
        return {"notes": [_COPY["no_candidates"]]}

    display_zone = cast_at.tzinfo
    place = chart.get("calendarBasis", {}).get("timeBasis", {}).get("place")
    if place:
        cast_at = cast_at.astimezone(zone_for(place))
    cast_day = ganzhi_date(cast_at)
    _, end = day_window(cast_day, cast_at)
    day_end = end.astimezone(cast_at.tzinfo)
    use = chart["useTrigram"]
    use_state = {"用卦": use["name"], "用五行": use["element"], "体五行": chart["bodyTrigram"]["element"]}
    rows = [
        candidate(
            rule_id="near_cast_hour", source="起课当时辰", kind="落地", scale="时",
            start=cast_at, end=day_end, target="用（所问事项）", role="用", state=use_state,
            condition=_TIMING["same_day"],
            basis=PLATFORM_BASIS, basis_level="产品口径",
        ),
        candidate(
            rule_id="near_ordinary_window", source="常理窗口", kind="落地", scale="日",
            start=day_end + timedelta(microseconds=1), end=day_window(cast_day + timedelta(days=ORDINARY_WINDOW_DAYS), cast_at)[1],
            target="用（所问事项）", role="用", state=use_state,
            condition=_COPY["ordinary_window"].format(ORDINARY_WINDOW_DAYS),
            basis=PLATFORM_BASIS, basis_level="产品口径",
        ),
        *_supporting_days(chart, cast_at, cast_day),
    ]
    for row in rows:
        for key in ("start", "end"):
            row[key] = row[key].astimezone(display_zone)
    return rows
