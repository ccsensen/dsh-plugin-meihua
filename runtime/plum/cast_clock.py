from datetime import datetime
import re

from plum.calendar_facts import CalendarError, resolve
from plum.calendar_facts.messages import messages
from plum.horary_clock import zone_for

OFFSET_PATTERN = r"[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]"


def resolve_cast_clock(raw, name, offset_hint, fold, now):
    """Resolve a casting-place clock and retain how the caller identified the place."""
    explicit = re.search(r"(Z|[+-]\d{2}:\d{2}(?::\d{2})?)$", raw) if isinstance(raw, str) else None
    offset = explicit[0] if explicit else offset_hint
    if offset_hint is not None and not explicit and (
            not isinstance(offset, str) or not re.fullmatch(OFFSET_PATTERN, offset)):
        raise CalendarError("INVALID_OFFSET")
    if name is not None:
        place, source = {"timezone": name}, "explicit_timezone"
    elif offset is not None:
        place, source = {"fixed_offset": offset}, "explicit_offset" if explicit else "asker_offset"
    else:
        place, source = {"timezone": "Asia/Shanghai"}, "default_beijing"
    if "fixed_offset" in place:
        place["timezone"] = str(zone_for(place)).removeprefix("UTC") or "+00:00"
    if raw is None:
        raw = (now.astimezone(zone_for(place)) if now.tzinfo else now).isoformat(timespec="seconds")
    spec = {"local_datetime": raw}
    if name and offset_hint is not None:
        spec["offset"] = offset_hint
    if fold is not None:
        spec["fold"] = fold
    spec["precision"] = "exact"
    r = resolve(spec, place)
    if r["utc_us"] is None:
        raise CalendarError("INVALID_CLOCK")
    if "fixed_offset" in place:
        place = {"fixed_offset": r["offset_s"]}
    return r, place, source


_CAST_MESSAGES, _FALLBACK = messages("起课")


def cast_error_details(exc):
    details = {k: v for k, v in exc.details.items() if not k.endswith("_us")}
    statement = _CAST_MESSAGES.get(exc.reason, _FALLBACK)
    if exc.reason == "INQUIRY_DAY_MISMATCH":
        statement = "所报问事日期与存盘起课日不符，请核对问事时刻和起课地时区。"
    if exc.reason == "OFFSET_ZONE_MISMATCH":
        statement += "请核对起课时区或偏移。"
    choices = details.get("choices", [])
    if choices:
        labels = []
        for item in choices:
            moment = datetime.fromisoformat(item["civil"])
            order = ("第一次" if item["fold"] == 0 else "第二次") if len(choices) > 1 else ""
            offset = moment.isoformat(timespec="seconds")[19:]
            labels.append(f"{order}{moment:%H:%M}（{'夏令时' if item['dst_s'] else '标准时'}，UTC{offset}）")
        details["choices"] = labels
    return {**details, "statement": statement}
