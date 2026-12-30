"""Derived index of the repository's published DE440s crossings."""
import hashlib
import json
from bisect import bisect_right
from datetime import datetime
from functools import cache
from pathlib import Path
from ..assets import asset

from .common import CalendarError, content_id, instant, utc

NAMES = "立春 雨水 惊蛰 春分 清明 谷雨 立夏 小满 芒种 夏至 小暑 大暑 立秋 处暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至 小寒 大寒".split()
SOURCE = asset(Path(__file__).resolve().parents[1] / "resources/calendar/solar-terms-1850-2149.three-source.v1.json")


@cache
def index():
    raw = SOURCE.read_bytes()
    source = json.loads(raw)
    rows = sorted((instant(datetime.fromisoformat(r["B_de440s"])), NAMES.index(r["term"]))
                  for r in source["rows"])
    if any(b[0] <= a[0] or b[1] != (a[1] + 1) % 24 for a, b in zip(rows, rows[1:])):
        raise ValueError("discontinuous DE440s table")
    groups = {"term": rows, "jie": [r for r in rows if r[1] % 2 == 0],
              "zhongqi": [r for r in rows if r[1] % 2], "lichun": [r for r in rows if r[1] == 0]}
    meta = {"source": source["schema_version"] + "/B_de440s", "index_sha256": content_id(rows),
            "source_sha256": hashlib.sha256(raw).hexdigest(), "comparison_precision_us": 1,
            "source_B_C_max_difference_s": source["stats"]["C_B_max_seconds"]}
    return groups, meta


def lookup(us, group):
    rows = index()[0][group]
    i = bisect_right(rows, (us, 24)) - 1
    if not 0 <= i < len(rows) - 1:
        raise CalendarError("CALENDAR_OUT_OF_RANGE", group=group,
                            start_us=rows[0][0], end_us=rows[-1][0])
    start, term = rows[i]
    end, following = rows[i + 1]
    return {"name": NAMES[term], "utc_us": start, "next_name": NAMES[following],
            "next_utc_us": end, "since_us": us - start, "until_us": end - us}


def absolute(us):
    facts = {group: lookup(us, group) for group in index()[0]}
    facts["solar_year"] = utc(facts["lichun"]["utc_us"]).year
    return facts
