"""Parallel date readings when a future Beijing new moon straddles midnight."""
import json
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from ..assets import asset

import sxtwl

DAY = timedelta(days=1)


def fields(day):
    return {"year": day.getLunarYear(), "month": day.getLunarMonth(),
            "day": day.getLunarDay(), "leap": day.isLunarLeap()}


def month_key(day):
    return day.getLunarYear(), day.getLunarMonth(), day.isLunarLeap()


def from_solar(d):
    return sxtwl.fromSolar(d.year, d.month, d.day)


TABLE = asset(Path(__file__).resolve().parents[1] / "resources/calendar/newmoon-critical.json")


@cache
def critical_months():
    months = {}
    table = json.loads(TABLE.read_bytes())
    # The table keeps every near-midnight future new moon as evidence; only
    # those within the published margin are uncertain enough to read two ways.
    for row in table["rows"]:
        if row["margin_s"] > table["margin_limit_s"]:
            continue
        key = row["year"], row["month"], row["leap"]
        start = date.fromisoformat(row["sxtwl_start"])
        alternate = date.fromisoformat(row["alternate_start"])
        end = start + DAY * sxtwl.getLunarMonthNum(*key)
        previous = from_solar(start - DAY)
        prev_start = start - DAY * previous.getLunarDay()
        months[key] = row, alternate, end
        months[month_key(previous)] = row, prev_start, alternate
    return months


def evidence(row, current, alternative):
    return {"label": "朔日临界", "new_moon_cst": row["new_moon_cst"],
            "margin_s": row["margin_s"], "sxtwl": current, "alternate": alternative}


def readings(d):
    day = from_solar(d)
    result = fields(day)
    entry = critical_months().get(month_key(day))
    if entry:
        row, start, end = entry
        if d < start:
            # The original first day becomes the previous month's last day.
            alt = fields(from_solar(d - DAY))
            alt["day"] += 1
        elif d >= end:
            alt = {k: row[k] for k in ("year", "month", "leap")}
            alt["day"] = 1
        else:
            alt = {**result, "day": (d - start).days + 1}
        if alt != result:
            result["critical"] = evidence(row, result.copy(), alt)
    return result


def convert(y, mo, d, leap):
    day = sxtwl.fromLunar(y, mo, d, leap)
    current = None
    if fields(day) == dict(year=y, month=mo, day=d, leap=leap):
        current = date(day.getSolarYear(), day.getSolarMonth(), day.getSolarDay())
    entry = critical_months().get((y, mo, leap))
    if entry:
        row, start, end = entry
        alt = start + DAY * (d - 1)
        if alt >= end:
            alt = None
        if current != alt:
            return current or alt, evidence(row, current and current.isoformat(), alt and alt.isoformat())
    if current is None:
        raise ValueError
    return current, None
