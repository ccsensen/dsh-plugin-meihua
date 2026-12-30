from __future__ import annotations

from datetime import datetime, timedelta, timezone
from importlib import import_module
from itertools import chain, islice
import json
import os
from pathlib import Path
from ..assets import asset, reading_copy

from plum.calendar_facts.common import instant
from plum.calendar_facts.clocks import standard_offset
from plum.horary_clock import day_window, ganzhi_date, zone_for

_COPY = reading_copy("timing_policy")

SCHEDULE_TYPES = ("none", "official_release", "counterparty_decision")
PACES = ("near", "far", "unknown")
KINDS = ("落地", "条件解除", "求测人状态", "支日事实")
SCALES = ("时", "日", "月")
BASIS_LEVELS = ("原典", "知识卡", "产品口径")
SYSTEMS = ("meihua",)
MAX_CANDIDATES = 8
MASTER_FLAG = "HECRS_HORARY_TIMING_CANDIDATES"
_SYSTEM_FLAG = "HECRS_MEIHUA_TIMING"
_LOCAL_FLAGS = {MASTER_FLAG: "MEIHUA_TIMING_CANDIDATES", _SYSTEM_FLAG: "MEIHUA_TIMING"}
POLICY = reading_copy("method")["timing_scope"]
SOURCES = json.loads(asset(Path(__file__).with_name("sources.json")).read_text(encoding="utf-8"))
OFFICIAL_HEADLINE = "以官方公布为准"
COUNTERPARTY_HEADLINE = "以对方通知为准"


def chart_clock(chart, moment):
    actual = chart.get("actual_input", {})
    place = actual.get("calendar_snapshot", {}).get("resolved", {}).get("place") or chart.get("calendarBasis", {}).get("timeBasis", {}).get("place")
    if place:
        return moment.astimezone(zone_for(place))
    name = actual.get("timezone")
    if not name:
        return moment
    field = "fixed_offset" if name.startswith(("+", "-")) else "timezone"
    return moment.astimezone(zone_for({field: name}))


class TimingInputError(ValueError):
    pass


def _aware(value, name):
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise TimingInputError(f"{name} 须为带时区的日期时间")
    return value


def flag(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None and name in _LOCAL_FLAGS:
        value = os.getenv(_LOCAL_FLAGS[name])
    return default if value is None else value.strip().lower() not in {"off", "false", "0", "no"}


def enabled(system: str) -> bool:
    if system not in SYSTEMS or not flag(MASTER_FLAG):
        return False
    return flag(_SYSTEM_FLAG)


def _module(system):
    if system not in SYSTEMS:
        return None
    name = f"{__name__}.{system}"
    try:
        return import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != name:
            raise
        return None


def focus_options(system: str) -> tuple[str, ...]:
    module = _module(system)
    return module.FOCUS_OPTIONS if module else ()


def _read_focus(system, focus):
    """Return recognized markers and whether the stored selection needs a note."""
    if focus is None:
        return None, False
    if not isinstance(focus, list) or not 1 <= len(focus) <= 4:
        return None, True
    options = focus_options(system)
    markers = ["婚姻" if system == "meihua" and item == "marriage" else item for item in focus]
    valid = [marker for marker in markers if marker in options]
    return list(dict.fromkeys(valid)) or None, len(valid) != len(markers)


def validate_focus(system, focus):
    markers, ignored = _read_focus(system, focus)
    if ignored:
        options = "、".join(focus_options(system)) or "无"
        raise TimingInputError(f"timing.focus 须选 1 至 4 个标记，可选：{options}")
    return markers


def merge_input(stored, patch):
    """Merge validated wire fields. A change away from official release retires its notice."""
    merged = {**(stored if isinstance(stored, dict) else {}), **(patch or {})}
    if patch and "schedule_type" in patch and patch["schedule_type"] != "official_release":
        merged.pop("official_schedule", None)
    return merged


def normalize_input(raw, system: str | None = None) -> dict:
    """Validate the timing block of a tool call.  Absent block means no hard inputs."""
    raw = {} if raw is None else raw
    extra = {}
    if system == "meihua" and isinstance(raw, dict) and "whole_number" in raw:
        from .meihua import validate_whole_number
        raw = raw.copy()
        extra["whole_number"] = validate_whole_number(raw.pop("whole_number"))
    if not isinstance(raw, dict) or set(raw) - {"schedule_type", "official_schedule", "stated_timeframe", "pace", "focus"}:
        raise TimingInputError("timing 应为仅含受支持字段的对象")
    schedule_type = raw.get("schedule_type", "none")
    pace = raw.get("pace", "unknown")
    if schedule_type not in SCHEDULE_TYPES or pace not in PACES:
        raise TimingInputError("timing.schedule_type 可取 none、official_release、counterparty_decision，pace 可取 near、far、unknown")
    official = raw.get("official_schedule")
    if official is not None and (not isinstance(official, str) or not official.strip() or len(official) > 120):
        raise TimingInputError("timing.official_schedule 须为 1 至 120 字的非空文本")
    stated = raw.get("stated_timeframe")
    if stated is not None:
        if not isinstance(stated, dict) or set(stated) - {"quote", "start", "end"} or not {"quote", "start", "end"} <= set(stated):
            raise TimingInputError("timing.stated_timeframe 需要 quote、start 和 end 三个字段")
        quote = stated["quote"]
        if not isinstance(quote, str) or not quote.strip() or len(quote) > 120:
            raise TimingInputError("timing.stated_timeframe.quote 须为 1 至 120 字的非空文本")
        try:
            start, end = (datetime.fromisoformat(stated[key]) for key in ("start", "end"))
        except (TypeError, ValueError) as exc:
            raise TimingInputError("timing.stated_timeframe 的 start 和 end 须为 ISO 日期时间") from exc
        if start.tzinfo is None or end.tzinfo is None or end < start:
            raise TimingInputError("timing.stated_timeframe 须带时区偏移，结束时间须等于或晚于开始时间")
        stated = {"quote": quote.strip(), "start": start, "end": end}
    focus = raw.get("focus")
    if system is not None:
        focus = validate_focus(system, focus)
    elif focus is not None and (not isinstance(focus, list) or not focus or len(focus) > 4
                              or any(not isinstance(item, str) or not item for item in focus)):
        raise TimingInputError("timing.focus 须为含 1 至 4 个非空标记的列表")
    return {"schedule_type": schedule_type, "pace": pace, "official_schedule": official and official.strip(),
            "stated_timeframe": stated, "focus": focus, **extra}


def source_references(basis, scope):
    key = basis
    refs = [dict(SOURCES[key], id=key)] if key in SOURCES else []
    if not refs:
        refs.append({"type": "平台约定", "id": basis, "scope": scope,
                     "reason": _COPY["cited"]
                               if refs else _COPY["uncited"]})
    return refs


def candidate(*, rule_id, source, kind, scale, start, end, condition, basis, basis_level, target=None, label=None,
              role=None, relation=None, state=None, references=None):
    """One row.  ``start``/``end`` are aware datetimes; ``basis`` is a card id, a source id or 产品口径."""
    if kind not in KINDS or scale not in SCALES or basis_level not in BASIS_LEVELS:
        raise ValueError("unsupported kind, scale or basis_level")
    if instant(_aware(end, "end")) < instant(_aware(start, "start")):
        raise ValueError("end before start")
    for name, value in (("rule_id", rule_id), ("source", source), ("condition", condition), ("basis", basis)):
        if not isinstance(value, str) or not value:
            raise ValueError(f"{name} must be a non-empty string")
    row = {"rule_id": rule_id, "source": source, "kind": kind, "scale": scale, "start": start, "end": end,
           "condition": condition, "basis": basis, "basis_level": basis_level}
    row.update(target=target or source, role=role or target or source, relation=relation or source,
               state=state or {}, references=references or source_references(basis, source))
    if label:
        row["label"] = label
    return row


def _public(row):
    out = {key: value for key, value in row.items() if key not in {"start", "end"}}
    out["start"], out["end"] = row["start"].isoformat(timespec="minutes"), row["end"].isoformat(timespec="minutes")
    out["start_utc"], out["end_utc"] = (row[key].astimezone(timezone.utc).isoformat() for key in ("start", "end"))
    subject = row["role"] if row["role"] == row["target"] else f"{row['role']}（{row['target']}）"
    out["statement"] = f"{subject}，{row['relation']}。{row['condition']}"
    return out


def _choose_indices(priority, count, limit):
    """Take distinct priority indices first, fill in time/input order, restore that order."""
    indices = dict.fromkeys(chain(priority, range(count)))
    return sorted(islice(indices, limit))


def _merge_windows(rows, required):
    groups = {}
    for row in rows:
        groups.setdefault((instant(row["start"]), instant(row["end"])), []).append(row)
    # Settle narrower windows first. Preserve the previous tie-break on evidence count.
    windows = sorted(groups.values(), key=lambda g: (instant(g[0]["end"]), -len(g), instant(g[0]["start"])))
    last = {r["rule_id"]: i for i, group in enumerate(windows) for r in group}
    seen = set()
    merged = []
    for group in windows:
        # Give new rules a slot before repeats, starting with those whose last window is closest.
        representatives = {}
        for j, item in enumerate(group):
            rule = item["rule_id"]
            if rule not in seen:
                representatives.setdefault(rule, j)
        priority = sorted(representatives, key=lambda rule: (rule not in required, last[rule]))
        primary = representatives[priority[0]] if priority else 0
        first = group[primary]
        row = dict(first)
        peers = [_public(item) for j, item in enumerate(group) if j != primary]
        if peers:
            row["stacked"] = peers
            row["entry_kind"] = first["kind"]
            if any(item["kind"] != first["kind"] for item in peers):
                row["kind"] = "多类并列"
        seen.update(item["rule_id"] for item in group)
        merged.append(row)
    return merged


def _rules(row):
    return {row["rule_id"], *(r["rule_id"] for r in row.get("stacked", ()))}


def _bounded(ordered, limit, required):
    first = {}
    for i, row in enumerate(ordered):
        for rule in _rules(row):
            first.setdefault(rule, i)
    mandatory = sorted({first[rule] for rule in required if rule in first})
    earliest = sorted(set(first.values()))
    selected = _choose_indices(chain(mandatory, earliest), len(ordered), limit)
    return [ordered[i] for i in selected]


def assemble(system, rows, cast_at, timing_input, *, horizon_days, notes=(), max_rows=None):
    """Order, bound and label the rows of one chart."""
    cast_at = _aware(cast_at, "cast_at")
    timing = timing_input
    base = {"schema_version": 2, "system": system, "policy": POLICY, "notes": list(notes), "primary": None}
    if timing["schedule_type"] == "official_release":
        return {**base, "notes": [], "headline": OFFICIAL_HEADLINE, "official_schedule": timing["official_schedule"],
                "needs_official_schedule": timing["official_schedule"] is None, "candidates": [],
                "suppressed_chart_candidates": len(rows)}
    module = _module(system)
    required = getattr(module, "REQUIRED_RULES", ())
    if max_rows is None:
        max_rows = getattr(module, "MAX_ROWS", MAX_CANDIDATES)
    cast_at = cast_at.astimezone(timezone.utc)
    horizon = cast_at + timedelta(days=horizon_days)
    live = [row for row in rows if row["end"] >= cast_at]
    kept = [row for row in live if row["start"] <= horizon]
    ordered = _merge_windows(kept, required)
    stated = timing["stated_timeframe"]
    head = []
    if stated and stated["end"] < cast_at:
        base["notes"].append("求测者提到的时间已过")
    elif stated:
        span = stated["end"] - stated["start"]
        scale = "日" if span >= timedelta(days=1, minutes=-1) else "时"
        head.append(candidate(rule_id="stated_timeframe", source="问句时间框", kind="落地", scale=scale,
                              start=stated["start"], end=stated["end"],
                              role="求测人陈述", relation="约定时间", state={"原话": stated["quote"]},
                              condition=f"求测者原话：{stated['quote']}", basis="产品口径", basis_level="产品口径"))
        for row in ordered:
            if row["end"] < stated["start"]:
                row["conflicts_with_stated_timeframe"] = True
            elif row["start"] > stated["end"]:
                row["after_stated_timeframe"] = True
    selected = _bounded(ordered, max_rows - len(head), required)
    visible = {rule for row in selected for rule in _rules(row)}
    dropped = len(live) - len(kept)
    if dropped:
        base["notes"].append("盘面不支持更远的应期")
    selected_ids = {id(row) for row in selected}
    candidates = [_public(row) for row in head + selected]
    result = {**base, "candidates": candidates,
              "additional_windows": [_public(row) for row in ordered if id(row) not in selected_ids],
              "omitted": len(ordered) - len(selected), "omitted_rules": sorted({r["rule_id"] for r in kept} - visible),
              "dropped_beyond_horizon": dropped, "horizon_days": horizon_days}
    if timing["schedule_type"] == "counterparty_decision":
        result["headline"] = COUNTERPARTY_HEADLINE
    return result


def build(system, chart, cast_at, raw_timing):
    """Read a stored chart. Obsolete markers must not discard its hard inputs."""
    if not flag(MASTER_FLAG):
        return None
    module = _module(system)
    if module is None:
        return None
    raw_focus = raw_timing.get("focus") if isinstance(raw_timing, dict) else None
    timing = normalize_input({**raw_timing, "focus": None} if raw_focus is not None else raw_timing,
                             system="meihua" if system == "meihua" else None)
    active = enabled(system) and timing["schedule_type"] != "official_release"
    timing["focus"], ignored = _read_focus(system, raw_focus)
    derived = module.derive(chart, cast_at, timing) if active else []
    rows, notes = (derived.get("rows", []), derived.get("notes", ())) if isinstance(derived, dict) else (derived, ())
    result = assemble(system, rows, cast_at, timing, horizon_days=module.HORIZON_DAYS,
                      max_rows=module.MAX_ROWS, notes=notes)
    if result["candidates"]:
        local = chart_clock(chart, cast_at)
        offset = standard_offset(instant(local), local.tzinfo)
        advance = int(local.utcoffset().total_seconds()) - offset
        result["standard_offset_seconds"] = offset
        result["clock_statement"] = "以下为当地标准时" + (f"，起课时当地钟面快 {advance//60} 分钟" if advance else "")
    if isinstance(derived, dict) and derived.get("facts"):
        result["facts"] = derived["facts"]
    if ignored:
        result["notes"].append("已忽略存盘中不受支持的取用标记。")
    result["focus_options"] = list(module.FOCUS_OPTIONS)
    used = list(timing["focus"] or module.DEFAULT_FOCUS) + list(getattr(module, "FOCUS_SCOPE", ()))
    result["focus_used"] = used if active else []
    return result
