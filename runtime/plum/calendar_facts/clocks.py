"""Invert clock intervals by intersecting affine pieces on the UTC axis."""
import json
from bisect import bisect_right
from datetime import timedelta
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from ..assets import asset
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from zoneinfo._common import load_data

from .common import CalendarError, DAY, HOUR, TICK, instant, utc, wall_us


ARCHIVE = asset(Path(__file__).resolve().parents[1] / "resources/calendar/timezones.zip")


@lru_cache(maxsize=1)
def zone_index():
    with ZipFile(ARCHIVE) as archive:
        return json.loads(archive.read("index.json"))


@lru_cache(maxsize=256)
def region_data(name):
    if not name:
        raise CalendarError("TIMEZONE_REQUIRED")
    index = zone_index()
    key = index["aliases"].get(name, name)
    if key not in index["eras"]:
        raise CalendarError("INVALID_TIMEZONE", name=name)
    with ZipFile(ARCHIVE) as archive:
        blob = archive.read("zones/" + key)
    initial, changes = index["eras"][key]
    ends = tuple(s * 1_000_000 for s, _ in changes)
    offsets = (initial, *(offset for _, offset in changes))
    cuts = tuple(sorted(set(ends).union(s * 1_000_000 for s in load_data(BytesIO(blob))[1])))
    version = "/".join((index["version"], index["sha256"]["tzdata.zi"], index["sha256"]["zones/" + key]))
    return (ZoneInfo.from_file(BytesIO(blob), key=name), version, cuts), ends, offsets


def region(name):
    return region_data(name)[0]


def standard_offset(us, zone):
    if isinstance(zone, ZoneInfo):
        _, ends, offsets = region_data(zone.key)
        return offsets[bisect_right(ends, us)]
    return zone.utcoffset(None) // timedelta(seconds=1)


def shift(us, basis, zone, longitude):
    dt = utc(us)
    if basis == "apparent":
        if longitude is None:
            raise CalendarError("LONGITUDE_REQUIRED")
        from plum.solar import toTrueSolarTime
        beijing_wall = (dt + timedelta(hours=8)).replace(tzinfo=None)
        return wall_us(toTrueSolarTime(beijing_wall, longitude)) - us
    if basis == "standard":
        return standard_offset(us, zone) * 1_000_000
    return dt.astimezone(zone).utcoffset() // TICK


def pieces(start, end, basis, zone, longitude, transitions):
    """UTC slabs with constant wall-minus-UTC, including POSIX TZif tail."""
    cuts = {start, end}
    if basis == "apparent":
        first = ((start + 8 * HOUR) // DAY + 1) * DAY - 8 * HOUR
        cuts.update(range(first, end, DAY))
    else:
        cuts.update(transitions[bisect_right(transitions, start):bisect_right(transitions, end)])
        # Beyond the last explicit transition, ZoneInfo applies the POSIX rule.
        pos = max(start, transitions[-1] if transitions else start)
        while pos < end:
            last = min(pos + 12 * HOUR, end)
            old = shift(pos, basis, zone, longitude)
            if pos != start and old != shift(pos-1, basis, zone, longitude):
                cuts.add(pos)
            if old != shift(last - 1, basis, zone, longitude):
                lo, hi = pos, last - 1
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    if shift(mid, basis, zone, longitude) == old:
                        lo = mid
                    else:
                        hi = mid
                cuts.add(hi)
            pos = last
    points = sorted(cuts)
    for lo, hi in zip(points, points[1:]):
        yield lo, hi, shift(lo, basis, zone, longitude)


def inverse(start, end, basis, context):
    zone, longitude, transitions = context
    intervals = []
    for lo, hi, offset in pieces(start - 2*DAY, end + 2*DAY, basis, zone, longitude, transitions):
        a, b = max(lo, start-offset), min(hi, end-offset)
        if a < b:
            if intervals and intervals[-1][1] == a:
                intervals[-1][1] = b
            else:
                intervals.append([a, b])
    return intervals


def civil_choices(wall, zone):
    naive = utc(wall).replace(tzinfo=None)
    choices = set()
    for fold in (0, 1):
        us = instant(naive.replace(tzinfo=zone, fold=fold))
        if utc(us).astimezone(zone).replace(tzinfo=None) == naive:
            choices.add(us)
    return [[us, us+1] for us in sorted(choices)]
