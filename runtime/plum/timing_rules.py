"""Computed month/day/hour candidates and validated dynamic timing display."""
from calendar import monthrange
from datetime import datetime, date, timedelta, time as clock_time
from zoneinfo import ZoneInfo


from plum.calendar_facts import CalendarError, lookup, resolve
from plum.calendar_facts.common import instant, utc
from plum.horary_clock import day_window, facts, ganzhi_date, place_for, zone_for
from .assets import reading_copy
from .evolution_rules import MONTH_ELEMENTS, MONTH_STATES
from .timing_score import score_signals, policy as score_policy
from .timing_copy import timing_basis
from .calendar_display import month_labels

_COPY = reading_copy("candidate")

TZ = ZoneInfo("Asia/Shanghai")
TIME_BRANCHES = {"乾": "戌亥", "坤": "未申", "震": "卯", "巽": "辰巳", "坎": "子", "离": "午", "艮": "丑寅", "兑": "酉"}
MONTH_BRANCHES = {**TIME_BRANCHES, "坤": "辰戌丑未申"}
BRANCH_HOURS = {"子": -1, "丑": 1, "寅": 3, "卯": 5, "辰": 7, "巳": 9,
                "午": 11, "未": 13, "申": 15, "酉": 17, "戌": 19, "亥": 21}
SOURCE_IDS = ["mh:timing_order", "mh:timing", "mh:time_images", "mh:season"]


class TimingOutputError(ValueError):
    code = "INVALID_MODEL_JSON"
def add_months(stamp, months):
    number = stamp.year * 12 + stamp.month - 1 + months
    year, month = divmod(number, 12)
    month += 1
    return stamp.replace(year=year, month=month, day=min(stamp.day, monthrange(year, month)[1]))


def _clamp_calendar_end(end, tz):
    try:
        lookup(instant(end), "lichun")
        return end
    except CalendarError as exc:
        if exc.reason != "CALENDAR_OUT_OF_RANGE":
            raise
        return min(end, utc(exc.details["end_us"]).astimezone(tz))


def _resolve_standard_edge(standard, months, place, tz):
    wall = add_months(standard, months)
    resolved = resolve({"local_datetime": wall.isoformat(), "clock_basis": "already_standard"}, place)
    return utc(resolved["utc_us"]).astimezone(tz)
def signals(chart):
    rows = {row["stage"]: row for row in chart["interactionReadings"]}
    result = []
    for stage, key in [("use", "useTrigram"), ("body_mutual", "bodyMutualTrigram"),
                       ("use_mutual", "useMutualTrigram"), ("changed", "changedUseTrigram")]:
        row = rows[stage]
        trigram = chart[key]
        result.append({"stage": stage, "stage_label": row["stageLabel"], "trigram": trigram["name"],
            "element": trigram["element"], "relation": row["relation"],
            "kind": "constraint" if row["relation"] == "用克体" else "consumption" if row["relation"] == "体生用" else "support",
            "branches": TIME_BRANCHES[trigram["name"]], "month_branches": MONTH_BRANCHES[trigram["name"]]})
    return result


def evidence(chart, branch, month_branch, items, scale="day"):
    matched = [dict(item) for item in items if branch in item["month_branches" if scale == "month" else "branches"]]
    future_states = MONTH_STATES[MONTH_ELEMENTS[month_branch]]
    for item in matched:
        item["seasonal_state"] = future_states[item["element"]]
    good = [item for item in matched if item["kind"] == "support"]
    bad = [item for item in matched if item["kind"] in {"constraint", "consumption"}]
    body_state = future_states[chart["bodyTrigram"]["element"]]
    scoring = score_signals(body_state, matched)
    kind = "mixed" if good and bad else "support" if good else "constraint" if any(item["kind"] == "constraint" for item in bad) else "consumption"
    labels = {
        "support": _COPY["support"], "constraint": _COPY["constraint"],
        "consumption": _COPY["consumption"], "mixed": _COPY["mixed"],
    }
    reasons = [
        _COPY["signal"].format(item["stage_label"], item["trigram"], item["element"],
                               item["relation"], branch, item["seasonal_state"])
        for item in matched
    ]
    return {"kind": kind, "score": scoring["score"], "grade": scoring["grade"], "score_audit": scoring["audit"],
        "possible_event": labels[kind],
        "explanation": "；".join(reasons) + _COPY["body_state"].format(body_state),
        "matched_signals": matched, "future_body_state": body_state, "source_ids": SOURCE_IDS.copy()}


def target_bounds(target, tz=TZ):
    if target in [None, ""]:
        return None
    if isinstance(target, str):
        start = end = date.fromisoformat(target)
    elif isinstance(target, dict):
        start = date.fromisoformat(target.get("start", target.get("date")))
        end = date.fromisoformat(target.get("end", target.get("date", target.get("start"))))
    else:
        raise ValueError("invalid target")
    if end < start:
        raise ValueError("reversed target")
    start_at = datetime.combine(start, clock_time.min, tzinfo=tz)
    end_at = datetime.combine(end + timedelta(days=1), clock_time.min, tzinfo=tz)
    return start_at, end_at


def intraday_candidates(chart, target_start, target_end):
    tz = target_start.tzinfo or TZ
    place = chart.get("calendarBasis", {}).get("timeBasis", {}).get("place") or place_for(target_start)
    items = signals(chart)
    rows = []
    day = target_start.date() - timedelta(days=1)
    last_day = target_end.date() + timedelta(days=1)
    while day <= last_day:
        for branch, hour in BRANCH_HOURS.items():
            wall_start = datetime.combine(day, clock_time.min) + timedelta(hours=hour)
            wall_end = wall_start + timedelta(hours=2)
            try:
                rs = resolve({"local_datetime": wall_start.isoformat(), "clock_basis": "already_standard"}, place)
                re_ = resolve({"local_datetime": wall_end.isoformat(), "clock_basis": "already_standard"}, place)
            except CalendarError:
                continue
            start = max(utc(rs["utc_us"]).astimezone(tz), target_start)
            end = min(utc(re_["utc_us"]).astimezone(tz), target_end)
            if end <= start or not any(branch in item["branches"] for item in items):
                continue
            try:
                month_branch = facts(start)["month_pillar"][1]
            except CalendarError:
                continue
            rows.append({"start": start.isoformat(), "end_exclusive": end.isoformat(),
                "branch": branch, "scale": "hour", **evidence(chart, branch, month_branch, items)})
        day += timedelta(days=1)
    return rows


def _date_span(row):
    start = datetime.fromisoformat(row["start"])
    end = datetime.fromisoformat(row["end_exclusive"])
    row["start_date"] = start.date().isoformat()
    row["end_date"] = (end - timedelta(microseconds=1)).date().isoformat()
    return row


def _window_title(row):
    start = datetime.fromisoformat(row["start"])
    end = datetime.fromisoformat(row["end_exclusive"])
    if row["scale"] == "hour":
        if start.date() == end.date():
            return f'{start:%H:%M}–{end:%H:%M}'
        return f'{start:%Y年%m月%d日%H:%M}—{end:%Y年%m月%d日%H:%M}'
    end -= timedelta(microseconds=1)
    if row["scale"] == "day":
        return f"{start.year}年{start.month}月{start.day}日"
    if start.year == end.year:
        return f"{start.year}年{start.month}月{start.day}日—{end.month}月{end.day}日"
    return f"{start.year}年{start.month}月{start.day}日—{end.year}年{end.month}月{end.day}日"


def _window_label(row):
    if row["scale"] == "hour":
        return row["branch"] + "时"
    if row["scale"] == "day":
        start = datetime.fromisoformat(row["start"])
        return f"{start.month}月{start.day}日"
    start = datetime.fromisoformat(row["start"])
    return f"{start.year}年{start.month}月"


def build_timing(chart, cast_at, target_time=None):
    stamp = datetime.fromisoformat(cast_at)
    place = chart.get("calendarBasis", {}).get("timeBasis", {}).get("place")
    if place:
        stamp = stamp.astimezone(zone_for(place))
    else:
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=TZ)
        place = place_for(stamp)
    tz = stamp.tzinfo
    standard = datetime.fromisoformat(facts(stamp)["selected_wall"])
    bounds = target_bounds(target_time, tz=tz)
    start = max(stamp, bounds[0]) if bounds else stamp
    raw_end = _resolve_standard_edge(standard, 24, place, tz) if bounds is None else bounds[1]
    end = _clamp_calendar_end(raw_end, tz)
    items = signals(chart)
    month_windows = []
    cursor = start
    while cursor < end:
        current = facts(cursor)
        branch = current["month_pillar"][1]
        a = cursor
        b = min(end, utc(current["absolute"]["jie"]["next_utc_us"]).astimezone(tz))
        cursor = b
        if not any(branch in item["month_branches"] for item in items):
            continue
        month_windows.append(_date_span({"start": a.isoformat(), "end_exclusive": b.isoformat(),
            "branch": branch, "scale": "month", **evidence(chart, branch, branch, items, "month")}))
    days = []
    if bounds is None or bounds[1] - bounds[0] <= timedelta(days=31):
        day = max(ganzhi_date(stamp) + timedelta(days=1), ganzhi_date(start))
        if bounds is None:
            day_limit = min(_resolve_standard_edge(standard, 1, place, tz), end)
            day_end = day_limit.date()
        else:
            day_limit = end
            day_end = min(bounds[1].date(), end.date())
        while day < day_end:
            win_start, win_finish = day_window(day, stamp)
            # Clip strictly within [start, day_limit) using civil midnight boundaries when target_time is fixed
            cur_s = max(win_start, start) if bounds is not None else win_start
            cur_e_us = instant(win_finish) + 1
            while instant(cur_s) < cur_e_us:
                try:
                    current = facts(cur_s)
                except CalendarError:
                    break
                pillar = current["day_pillar"]
                if not any(pillar[1] in item["branches"] for item in items):
                    break
                stop_us = min(cur_e_us, current["absolute"]["jie"]["next_utc_us"])
                stop_dt = utc(stop_us).astimezone(tz)
                days.append(_date_span({
                    "start": cur_s.isoformat(),
                    "end_exclusive": stop_dt.isoformat(),
                    "date": day.isoformat(),
                    "label": f"{day.isoformat()}（{pillar}日）",
                    "branch": pillar[1],
                    "scale": "day",
                    **evidence(chart, pillar[1], current["month_pillar"][1], items),
                }))
                cur_s = stop_dt
            day += timedelta(days=1)
    hours = []
    if bounds and bounds[1] - bounds[0] <= timedelta(days=2):
        hour_start, hour_end = max(bounds[0], stamp), min(bounds[1], end)
        if hour_end > hour_start:
            hours = [_date_span(row) for row in intraday_candidates(chart, hour_start, hour_end)]
    scale_order = {"hour": 0, "day": 1, "month": 2}
    pool = sorted(month_windows + days + hours, key=lambda row: (row["start"], scale_order[row["scale"]]))
    for index, row in enumerate(pool, 1):
        row["candidate_id"] = f"candidate_{index}"
        row["label"] = _window_label(row)
        row["title"] = _window_title(row)
    return {"status": "pending_selection", "windows": [], "judgements": [], "important_dates": [],
        "monthly_candidates": month_windows, "daily_candidates": days, "hourly_candidates": hours,
        "candidate_pool": pool, "target_time": target_time,
        "description": _COPY["summary"],
        "analysis_range": {"start": start.isoformat(), "end_exclusive": end.isoformat(),
            "first_month_end_exclusive": min(_resolve_standard_edge(standard, 1, place, tz), end).isoformat(),
            "label": _COPY["target"] if bounds else _COPY["default_range"]},
        "coverage": {"status": "rule_candidates" if pool else "no_clear_signal", "native_status": chart["timingCoverage"]["status"],
            "note": _COPY["scope"]},
        "grading_policy": _COPY["grading"],
        "rule_version": "meihua-timing-dynamic-20261124.1", "score_policy": score_policy()["version"],
        "basis": timing_basis(chart)}
