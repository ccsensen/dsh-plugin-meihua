"""Host-side access to the frozen standard-clock and absolute calendar projections."""
from datetime import date, timedelta
from functools import lru_cache

from .calendar_facts import lookup, project, resolve
from .calendar_facts.common import instant, utc
from .calendar_facts.resolve import context


def zone_for(place):
    return context(place)[0][0]


def place_for(moment):
    name = getattr(moment.tzinfo, "key", None) or getattr(moment.tzinfo, "zone", None)
    return {"timezone": name} if name else {"fixed_offset": int(moment.utcoffset().total_seconds())}


@lru_cache(maxsize=512)
def _facts(us, place_items):
    place = dict(place_items)
    local = utc(us).astimezone(zone_for(place))
    return project(resolve({"local_datetime": local.isoformat()}, place), "meihua")["facts"]


def facts(moment):
    return _facts(instant(moment), tuple(place_for(moment).items()))


def ganzhi_date(moment):
    return date.fromisoformat(facts(moment)["day_base"])


@lru_cache(maxsize=512)
def _day_start(day, place_items):
    slot = resolve({"precision": "branch", "clock_basis": "already_standard",
                    "local_datetime": day.isoformat(), "hour_branch": "子"}, dict(place_items))
    return utc(slot["utc_intervals"][0][0])


def day_window(day, cast_at):
    place = tuple(place_for(cast_at).items())
    start = max(cast_at, _day_start(day, place))
    end = _day_start(day + timedelta(days=1), place) - timedelta(microseconds=1)
    return start.astimezone(cast_at.tzinfo), end.astimezone(cast_at.tzinfo)


def hour_window(moment, offset=0):
    us = instant(moment)
    for _ in range(offset + 1):
        local = utc(us).astimezone(moment.tzinfo)
        a, b = next(pair for pair in facts(local)["hour_window"]["utc_intervals"] if pair[0] <= us < pair[1])
        us = b
    return utc(a).astimezone(moment.tzinfo), utc(b).astimezone(moment.tzinfo)


def jie_changes(start, finish):
    us, end = instant(start), instant(finish)
    while (us := lookup(us, "jie")["next_utc_us"]) <= end:
        moment = utc(us).astimezone(start.tzinfo)
        yield moment, facts(moment)
