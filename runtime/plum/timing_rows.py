"""The product's three-level candidate pool (hour / day / month) in the dialogue's row shape.

The product chart and the dialogue tool answer the same question, "which time
windows does the chart support", and must not carry two structures. The rules in
:mod:`.timing_rules` compute the pool once; this module renders it with the keys
of :func:`plum.horary_timing.candidate` (``rule_id/source/kind/scale/start/end/
condition/basis/basis_level/target``) so the main answer can read hour, day and
month windows next to the near-matter rows the dialogue already receives.

Nothing here judges success. A row is a condition under which something could
land, with the rule that produced it and the engine's own grade.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from .timing_rules import TZ, build_timing

POLICY = "meihua_candidate_pool.v1"
SCALE_LABELS = {"hour": "时", "day": "日", "month": "月"}
SCALE_KEYS = {"hour": "hourly", "day": "daily", "month": "monthly"}
MAX_ROWS = {"hourly": 12, "daily": 15, "monthly": 12}
KIND_LABELS = {"support": "落地", "mixed": "落地", "constraint": "条件解除", "consumption": "条件解除"}


def _iso(stamp: datetime) -> str:
    return stamp.isoformat(timespec="minutes")


def _row(candidate: dict) -> dict:
    start = datetime.fromisoformat(candidate["start"]).astimezone(TZ)
    end = datetime.fromisoformat(candidate["end_exclusive"]).astimezone(TZ) - timedelta(minutes=1)
    scale = candidate["scale"]
    return {
        "candidate_id": candidate["candidate_id"],
        "rule_id": f"meihua_pool_{scale}",
        "source": "梅花应期候选",
        "kind": KIND_LABELS.get(candidate["kind"], "落地"),
        "scale": SCALE_LABELS[scale],
        "start": _iso(start), "end": _iso(end),
        "label": candidate["label"], "title": candidate["title"],
        "condition": candidate["explanation"],
        "grade": candidate.get("grade") or "—",
        "basis": "、".join(candidate["source_ids"]),
        "basis_level": "原典",
    }


def target_from_timing(timing_input) -> dict | None:
    """The dialogue's ``stated_timeframe`` as the product's ``target_time`` date range."""
    stated = (timing_input or {}).get("stated_timeframe") if isinstance(timing_input, dict) else None
    if not isinstance(stated, dict):
        return None
    try:
        start, end = stated["start"], stated["end"]
        if isinstance(start, str):
            start = datetime.fromisoformat(start)
        if isinstance(end, str):
            end = datetime.fromisoformat(end)
        return {"start": start.astimezone(TZ).date().isoformat(), "end": end.astimezone(TZ).date().isoformat()}
    except (KeyError, TypeError, ValueError):
        return None


def candidate_pool(chart: dict, cast_at: datetime, target_time: dict | str | None = None) -> dict:
    """Hour, day and month windows for ``chart``, bounded and in the shared row shape."""
    timing = build_timing(chart, cast_at.isoformat(), target_time)
    pool = {"policy": POLICY, "rule_version": timing["rule_version"], "score_policy": timing["score_policy"],
            "analysis_range": timing["analysis_range"], "coverage": timing["coverage"]["status"]}
    for scale, key in SCALE_KEYS.items():
        rows = [_row(item) for item in timing["candidate_pool"] if item["scale"] == scale]
        limit = MAX_ROWS[key]
        pool[key] = rows[:limit]
        if len(rows) > limit:
            pool[f"{key}_omitted"] = len(rows) - limit
    return pool
