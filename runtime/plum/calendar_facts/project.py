from copy import deepcopy
from datetime import datetime, timedelta

from .lunar import readings

from .clocks import inverse, pieces, shift
from .common import BRANCHES, STEMS, CalendarError, DAY, HOUR, identify, iso_wall, utc, wall_us
from .resolve import clock_fields, context, version_fields
from .hour_boundary import hour_window_offsets, within_hour_boundary
from .terms import NAMES, absolute

# The named Meihua proposal advances both bases. Its adoption is a caller decision.
def _policy(clock, lunar_rollover, absolute_groups):
    return {"clock": clock, "day_rollover": "late", "lunar_rollover": lunar_rollover,
            "absolute_groups": absolute_groups}


POLICIES = {
    "meihua": _policy("standard", "midnight", ["jie"]),
    "meihua_zi": _policy("standard", "day_base", ["jie"]),
}


def policy_for(request):
    params = {"system": request} if isinstance(request, str) else dict(request)
    system = params.get("system")
    if system not in POLICIES:
        raise CalendarError("INVALID_POLICY")
    template = POLICIES[system]
    clock, rollover = template["clock"], template["day_rollover"]
    allowed = {"system"}
    if params.keys()-allowed or rollover not in ("late", "midnight"):
        raise CalendarError("INVALID_POLICY")
    return {"system": system, "clock": clock, "day_rollover": rollover, "lunar_rollover": template["lunar_rollover"],
            "absolute_groups": list(template["absolute_groups"])}


def hour_window(wall, basis, ctx):
    since, until = hour_window_offsets(wall)
    start, end = wall - since, wall + until
    return {"start": iso_wall(start), "end": iso_wall(end), "since_us": wall-start,
            "until_us": end-wall, "utc_intervals": inverse(start, end, basis, ctx)}


def day_hour_indices(dt, rollover):
    """Sexagenary day and double-hour indices on the already selected wall clock."""
    day = dt.date() + timedelta(days=int(dt.hour == 23 and rollover == "late"))
    return day, (day.toordinal() - 730126) % 60, (dt.hour + 1) // 2 % 12


def declared_anchor(wall, declared):
    """Nearest wall instant inside the double hour the person stated.

    The selected clock can fall outside the stated hour, most often after the apparent-time
    correction. The stated hour then fixes the day as well as the hour: a 23:34 birth stated
    as 子 that converts to 22:27 belongs to the 子 hour starting that night, not to the one
    that began at the previous midnight, almost a day before the birth.
    """
    first = wall//DAY*DAY + (2*BRANCHES.index(declared)-1)%24*HOUR
    spans = ((first+shift_days*DAY, first+shift_days*DAY+2*HOUR) for shift_days in (-1, 0, 1))
    return min((start if wall < start else end-1 for start, end in spans), key=lambda edge: abs(edge-wall))


def snapshot(us, policy, ctx):
    clocks = clock_fields(us, ctx)
    basis = policy["clock"]
    wall = us + shift(us, basis, *ctx[:2])
    dt = utc(wall)
    window = hour_window(wall, basis, ctx)
    day, d, h = day_hour_indices(dt, policy["day_rollover"])
    lunar_base = day if policy["lunar_rollover"] == "day_base" else dt.date()
    lunar = readings(lunar_base)
    absfacts = absolute(us)
    y = absfacts["solar_year"]-4
    month = NAMES.index(absfacts["jie"]["name"])//2
    general = -(NAMES.index(absfacts["zhongqi"]["name"])+1)//2
    return {**clocks, "selected_wall": iso_wall(wall), "hour_window": window,
            "hour_index": h, "hour_branch": BRANCHES[h], "hour_number": h+1,
            "day_base": day.isoformat(), "lunar_base": lunar_base.isoformat(), "lunar": lunar,
            "lunar_year_branch": BRANCHES[(lunar["year"]-4)%12],
            "absolute": absfacts, "term": absfacts["term"]["name"], "jie": absfacts["jie"]["name"],
            "zhongqi": absfacts["zhongqi"]["name"], "year_pillar": STEMS[y%10]+BRANCHES[y%12],
            "month_pillar": STEMS[(2*y+2+month)%10]+BRANCHES[(2+month)%12],
            "day_pillar": STEMS[d%10]+BRANCHES[d%12],
            "hour_pillar": STEMS[(2*d+h)%10]+BRANCHES[h], "month_general": BRANCHES[general%12]}


def partitions(intervals, policy, ctx):
    for start, end in intervals:
        for lo, hi, offset in pieces(start, end, policy["clock"], *ctx):
            while lo < hi:
                facts = snapshot(lo, policy, ctx)
                # Split on both odd hours and midnight (civil lunar date).
                midnight = ((lo+offset)//DAY+1)*DAY-offset
                stop = min(hi, midnight, lo+facts["hour_window"]["until_us"],
                           facts["absolute"]["term"]["next_utc_us"])
                yield {"reason": "reported_range", "utc_interval": [lo, stop], "facts": facts}
                lo = stop


def project(resolved, system_policy):
    policy = policy_for(system_policy)
    ctx, digest = context(resolved["place"])
    if resolved["versions"] != version_fields(digest, resolved["versions"].get("caller")):
        raise CalendarError("VERSION_MISMATCH")
    us = resolved["utc_us"]
    if us is None:
        facts = None
        candidates = list(partitions(resolved["utc_intervals"], policy, ctx))
    else:
        facts = snapshot(us, policy, ctx)
        candidates = [{"reason": "reported", "facts": facts}]
        window = facts["hour_window"]
        left, right = next(pair for pair in window["utc_intervals"] if pair[0] <= us < pair[1])
        for distance, other in ((window["since_us"], left-1), (window["until_us"], right)):
            if within_hour_boundary(distance):
                candidates.append({"reason": "hour_boundary", "facts": snapshot(other, policy, ctx)})
        declared = resolved["raw"].get("hour_branch")
        if declared and declared != facts["hour_branch"]:
            anchor = declared_anchor(wall_us(datetime.fromisoformat(facts["selected_wall"])), declared)
            for a, _ in inverse(anchor, anchor+1, policy["clock"], ctx):
                candidates.append({"reason": "declared_hour", "facts": snapshot(a, policy, ctx)})
    fields = ("year_pillar", "month_pillar", "day_pillar", "hour_pillar", "hour_branch",
              "month_general", "day_base", "lunar_base", "lunar", "term", "jie", "zhongqi")
    stable = {}
    divergent = []
    for key in fields:
        first = candidates[0]["facts"][key]
        if all(c["facts"][key] == first for c in candidates):
            stable[key] = first
        else:
            divergent.append(key)
    result = {"resolved_id": resolved["id"], "policy": policy, "facts": facts,
              "stable": stable, "divergent": divergent, "candidates": candidates}
    if "lunar_conversions" in resolved:
        result["lunar_conversions"] = deepcopy(resolved["lunar_conversions"])
    return identify(result)
