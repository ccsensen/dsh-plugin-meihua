import re
from copy import deepcopy
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from importlib.metadata import version

from .lunar import convert

from .clocks import civil_choices, inverse, region, shift, standard_offset
from .common import (BRANCHES, CalendarError, DAY, HOUR, TICK, identify, iso_wall,
                     utc, wall_us)
from .terms import index

OFFSET = re.compile(r"([+-])(\d{2}):(\d{2})(?::(\d{2}))?")
LOCAL = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?)(.*))?")
BASES = {"civil": "civil", "already_standard": "standard", "already_apparent": "apparent"}


def offset_s(value):
    if value == "Z":
        return 0
    if type(value) is int and abs(value) < 86400:
        return value
    m = OFFSET.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise CalendarError("INVALID_OFFSET")
    sign, h, minute, s = m.groups()
    if int(h) > 23 or int(minute) > 59 or int(s or 0) > 59:
        raise CalendarError("INVALID_OFFSET")
    return (1 if sign == "+" else -1) * (3600*int(h) + 60*int(minute) + int(s or 0))


def parse_local(value, calendar, leap, readings=None):
    m = LOCAL.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise CalendarError("INVALID_FORMAT")
    day, clock, suffix = m.groups()
    y, mo, d = map(int, day.split("-"))
    try:
        if calendar == "lunar":
            if not (1800 <= y <= 2200 and 1 <= mo <= 12 and 1 <= d <= 30):
                raise ValueError
            base, alternatives = convert(y, mo, d, leap)
            if alternatives and readings is not None:
                readings[value] = alternatives
        elif calendar == "gregorian" and not leap:
            base = date(y, mo, d)
        else:
            raise ValueError
    except ValueError:
        raise CalendarError("INVALID_DATE") from None
    try:
        dt = datetime.combine(base, time.fromisoformat(clock) if clock else time())
    except ValueError:
        raise CalendarError("INVALID_CLOCK") from None
    return wall_us(dt), bool(clock), offset_s(suffix) if suffix else None


def context(place):
    lon = place.get("longitude")
    if lon is not None:
        try:
            lon = Decimal(str(lon))
            if not lon.is_finite() or abs(lon) > 180:
                raise ValueError
        except (InvalidOperation, ValueError):
            raise CalendarError("INVALID_LONGITUDE") from None
    if "fixed_offset" in place:
        seconds = offset_s(place["fixed_offset"])
        zone = timezone(timedelta(seconds=seconds))
        label = str(zone).removeprefix("UTC") or "+00:00"
        if place.get("timezone") not in (None, label):
            raise CalendarError("INVALID_TIMEZONE")
        return (zone, lon, ()), f"fixed/{seconds}"
    name = place.get("timezone")
    if name is not None and not isinstance(name, str):
        raise CalendarError("INVALID_TIMEZONE")
    zone, digest, transitions = region(name)
    return (zone, lon, transitions), digest


def wall_fields(us):
    day, within_day = divmod(us, DAY)
    return {"date": utc(day*DAY).date().isoformat(), "day_us": within_day,
            "hour_branch": BRANCHES[((within_day+HOUR)//(2*HOUR))%12]}


def clock_fields(us, ctx):
    zone, lon, _ = ctx
    local = utc(us).astimezone(zone)
    offset = local.utcoffset() // timedelta(seconds=1)
    std = standard_offset(us, zone)
    apparent = shift(us, "apparent", zone, lon) if lon is not None else None
    return {"utc_us": us, "civil": local.isoformat(), "fold": local.fold, "offset_s": offset,
            "dst_s": offset-std, "standard_offset_s": std, "standard": iso_wall(us+std*1_000_000),
            "apparent": iso_wall(us+apparent) if apparent is not None else None,
            "standard_wall": wall_fields(us+std*1_000_000),
            "apparent_wall": wall_fields(us+apparent) if apparent is not None else None,
            "apparent_minus_standard_us": apparent-std*1_000_000 if apparent is not None else None}


def version_fields(tzversion, versions):
    return {"schema": "calendar_facts.v2", "algorithm": "calendar_facts/2.0",
            "solar": "ch01.toTrueSolarTime/v1", "lunar": "sxtwl/"+version("sxtwl"),
            "tzif": tzversion, "calendar": index()[1].copy(), "caller": deepcopy(versions or {})}


def resolve(raw, place, versions=None):
    if not isinstance(raw, dict) or not isinstance(place, dict):
        raise CalendarError("INVALID_FORMAT")
    raw, place = deepcopy(raw), deepcopy(place)
    calendar = raw.get("calendar", "gregorian")
    leap = raw.get("leap", False)
    if type(leap) is not bool:
        raise CalendarError("INVALID_DATE")
    lunar_readings = {}
    start, has_clock, embedded = parse_local(raw.get("local_datetime"), calendar, leap, lunar_readings)
    offsets = [v for v in (embedded, offset_s(raw["offset"]) if raw.get("offset") is not None else None)
               if v is not None]
    fold = raw.get("fold")
    if fold is not None and (type(fold) is not int or fold not in (0, 1)):
        raise CalendarError("FOLD_MISMATCH")
    flags = {"birth_time_already_standardized": "already_standard",
             "birth_time_already_true_solar": "already_apparent"}
    if "clock_basis" in raw and not isinstance(raw["clock_basis"], str):
        raise CalendarError("INVALID_FORMAT", field="clock_basis")
    selected = {raw["clock_basis"]} if "clock_basis" in raw else set()
    for flag, name in flags.items():
        if type(raw.get(flag, False)) is not bool:
            raise CalendarError("INVALID_FORMAT", field=flag)
        if raw.get(flag):
            selected.add(name)
    if len(selected) > 1:
        raise CalendarError("CLOCK_BASIS_CONFLICT")
    basis = BASES.get(next(iter(selected), "civil"))
    precision = raw.get("precision", "exact" if has_clock else "unknown")
    branch = raw.get("hour_branch")
    if not basis or (branch is not None and branch not in list(BRANCHES)):
        raise CalendarError("INVALID_FORMAT")
    end = start+1
    if precision == "interval":
        end, timed, end_offset = parse_local(raw.get("end_local"), calendar, leap, lunar_readings)
        if not timed or end_offset is not None or not has_clock or start >= end:
            raise CalendarError("INVALID_CLOCK")
    elif precision == "branch" and branch and not has_clock:
        start += (2*BRANCHES.index(branch)-1)*HOUR
        end = start+2*HOUR
    elif precision == "unknown" and not has_clock:
        end = start+DAY
    elif precision != "exact" or not has_clock:
        raise CalendarError("INVALID_CLOCK")
    ctx, tzversion = context(place)
    if raw.get("absolute_offset_required") and not offsets:
        raise CalendarError("OFFSET_REQUIRED")
    meta = version_fields(tzversion, versions)
    data = {"raw": raw, "place": place, "versions": meta, "precision": precision,
            "conditional": bool(place.get("substitute_place")), "basis": basis}
    if lunar_readings:
        data["lunar_conversions"] = lunar_readings
    if precision == "exact" and basis == "civil":
        intervals = civil_choices(start, ctx[0])
    else:
        intervals = inverse(start, end, basis, ctx)
    if not intervals:
        raise CalendarError("NONEXISTENT_LOCAL_TIME")
    if precision != "exact":
        if offsets or fold is not None:
            raise CalendarError("INVALID_FORMAT", field="interval offset/fold")
        return identify({**data, "utc_us": None, "utc_intervals": intervals})
    options = [clock_fields(a, ctx) for a, _ in intervals]
    choices = [c for c in options if all(c["offset_s"] == v for v in offsets)]
    if not choices:
        raise CalendarError("OFFSET_ZONE_MISMATCH", choices=options)
    if fold is not None:
        choices = [c for c in choices if c["fold"] == fold]
        if not choices:
            raise CalendarError("FOLD_MISMATCH", choices=options)
    if raw.get("selected_utc_us") is not None:
        choices = [c for c in choices if c["utc_us"] == raw["selected_utc_us"]]
        if not choices:
            raise CalendarError("INVALID_CLOCK", choices=options)
    if len(choices) != 1:
        raise CalendarError("AMBIGUOUS_LOCAL_TIME", choices=choices)
    choice = choices[0]
    evidence = [key for key in ("offset", "fold", "selected_utc_us") if raw.get(key) is not None]
    if embedded is not None:
        evidence.append("iso_offset")
    return identify({**data, **choice, "legal_choice_count": len(options),
                     "selection_source": evidence or ["unique"], "utc_intervals": [[choice["utc_us"], choice["utc_us"]+1]]})
