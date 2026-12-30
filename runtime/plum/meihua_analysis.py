"""Meihua evidence kept outside the original chart, display and cache keys."""
from __future__ import annotations

import json
import logging
from copy import deepcopy

from .scene_rules import scene_for_view
from . import meihua, meihua_day
from .horary_timing.meihua import _scale_basis, _whole_numbers, timing_restriction

logger = logging.getLogger(__name__)

# The engine also serves direct callers. Partition its extra evidence before
# serializing a new record, never by rewriting a previously stored chart.
_EVIDENCE = ("indirectAnalysis", "dayAnalysis", "sceneAnalysis")
_PAIR = ("originalNumbers", "pairSum", "upperCalculation", "lowerCalculation", "calculationText")


def original(data):
    """Return the source record without derived commentary or default metadata."""
    chart = data["chart"].copy()
    for key in _EVIDENCE:
        chart.pop(key, None)
    actual = data["input"].copy()
    if actual.get("addition_strategy") == "question_seq":
        for key in ("addition_strategy", "addition_value", "addition_detail"):
            actual.pop(key, None)
    meta = chart.get("castMeta") or {}
    if actual.get("method") == "number_pair" and isinstance(meta.get("resolvedNumbers"), dict):
        numbers = meta["resolvedNumbers"].copy()
        for key in _PAIR:
            numbers.pop(key, None)
        if "movingCalculation" in numbers:
            numbers["movingCalculation"] = dict(numbers["movingCalculation"])
            numbers["movingCalculation"].pop("resolvedNumber", None)
        chart["castMeta"] = {**meta, "resolvedNumbers": numbers}
    return {**data, "chart": chart, "input": actual}


def _pair_details(chart, actual):
    meta = meihua.with_pair_details(chart, actual).get("castMeta") or {}
    numbers = meta.get("resolvedNumbers") or {}
    if not numbers.get("calculationText"):
        return None
    result = {k: numbers[k] for k in _PAIR if k in numbers}
    moving = numbers.get("movingCalculation") or {}
    if "resolvedNumber" in moving:
        result["movingCalculation"] = {"resolvedNumber": moving["resolvedNumber"]}
    return result


def _envelope(analysis, errors):
    rules = set()
    for key, rule in (("additionDetail", "MH1"), ("indirectAnalysis", "MH2"),
                      ("dayAnalysis", "MH3"), ("sceneAnalysis", "MH4"),
                      ("numberPairDetails", "MH5"), ("wholeNumberBasis", "MH9"),
                      ("timingRestriction", "MH9")):
        if analysis.get(key):
            rules.add(rule)
    for row in (analysis.get("sceneAnalysis") or {}).get("rows", []):
        for key, rule in (("control", "MH6"), ("effort", "MH7"), ("harmony", "MH8")):
            if key in row:
                rules.add(rule)
    status = ("partial" if analysis else "failed") if errors else ("success" if analysis else "skipped")
    result = {"schema_version": "1.0", "rule_version": "1.0",
              "status": status, "applied_rules": sorted(rules), "analysis": analysis}
    if errors:
        result["warnings"] = list(dict.fromkeys(errors))
    return result


_TIMING_KEYS = ("wholeNumberBasis", "timingRestriction")


def timing_snapshot(extra):
    """Keep only the verified MH9 details for the selected turn and cast."""
    analysis = extra.get("analysis") or {}
    return {key: analysis[key] for key in _TIMING_KEYS if key in analysis}


def _collect(data, *, stored=None, source=None, review=None, timing=None, timing_source=None,
             timing_view=None, question_scene=None, effort_role=None, include_day_analysis=None):
    archive = stored or {}
    analysis = deepcopy(archive.get("analysis") or {})
    errors = list(archive.get("warnings") or ())
    actual, chart = data.get("input") or {}, data.get("chart") or {}
    question = actual.get("question") or chart.get("question") or ""

    def compute(key, get_value):
        try:
            value = get_value()
            if value is not None:
                json.dumps(value, allow_nan=False)
                analysis[key] = value
        except Exception:
            logger.warning("Meihua optional analysis unavailable: %s", key, exc_info=True)
            errors.append(key)

    if review:
        compute("inputReview", review)
    if actual.get("method") == "time" and "question_seq" in actual and "additionDetail" not in analysis:
        compute("additionDetail", lambda: actual.get("addition_detail") or
                meihua.resolve_addition(actual, actual.get("question_seq", 1)))
    method = (chart.get("castMeta") or {}).get("method", actual.get("method"))
    if method == "number_pair" and "numberPairDetails" not in analysis:
        compute("numberPairDetails", lambda: _pair_details(chart, actual))
    if chart.get("indirectAnalysis"):
        compute("indirectAnalysis", lambda: chart["indirectAnalysis"])
    elif source is not None:
        # Only a new calculation promises this section. Its absence on an old
        # record is expected and must never trigger a new cast.
        errors.append("indirectAnalysis")

    def scene():
        original_scene = analysis.get("sceneAnalysis") or chart.get("sceneAnalysis") or {}
        previous = actual.get("question_scene") or original_scene.get("scene")
        category = question_scene or previous or (meihua.explicit_scene(source) if source else None)
        role = effort_role
        if not role and category and category == previous:
            role = actual.get("effort_role") or original_scene.get("effortRole")
        if source and category and not role and not question_scene:
            role = meihua.explicit_effort_role(source)
        return scene_for_view(chart, category, role)

    if question_scene or effort_role or "sceneAnalysis" not in analysis:
        compute("sceneAnalysis", scene)
    if include_day_analysis is False:
        analysis.pop("dayAnalysis", None)
    elif include_day_analysis or chart.get("dayAnalysis") or actual.get("include_day_analysis"):
        if "dayAnalysis" not in analysis:
            compute("dayAnalysis", lambda: chart.get("dayAnalysis") or meihua_day.analyze(
                {**chart, "indirectAnalysis": analysis.get("indirectAnalysis")}))

    if timing_view is not None:
        # An empty view explicitly clears the scale for this reply only.
        for key in _TIMING_KEYS:
            analysis.pop(key, None)
            if key in timing_view:
                analysis[key] = timing_view[key]
        return _envelope(analysis, errors)

    timing = timing or {}
    whole = timing.get("whole_number") or {}
    wording = source or (timing_source if whole else None)
    # A verified quote can be shorter than the user's question. Keep any
    # date restriction on the analysis without editing schedule_type or focus.
    compute("timingRestriction", lambda: data.get("timing_restriction") or
            timing_restriction(wording, timing) or timing_restriction(question, timing) or
            timing_restriction(whole.get("quote")))

    def whole_number_basis():
        fact = _whole_numbers(chart)
        basis = _scale_basis(
            {**chart, "sceneAnalysis": analysis.get("sceneAnalysis")},
            {"pace": "unknown", **timing}, fact)
        if whole:
            # Near and unspecified legacy tables need not contain number facts.
            basis["variants"] = fact["variants"]
        return basis

    analysis.pop("wholeNumberBasis", None)
    if not analysis.get("timingRestriction") and (whole or timing.get("pace") == "far"):
        compute("wholeNumberBasis", whole_number_basis)
    return _envelope(analysis, errors)


def collect(data, **kwargs):
    """Optional evidence cannot veto an otherwise valid cast or historical read."""
    try:
        return _collect(data, **kwargs)
    except Exception:
        logger.warning("Meihua supplemental evidence unavailable", exc_info=True)
        return _envelope({}, ["analysis"])


def for_reply(raw, extra=None):
    """Join facts only for a single dialogue view, never the database record."""
    extra = extra or raw.get("additional_analysis") or {}
    analysis = extra.get("analysis") or {}
    chart = raw.get("chart") or {}
    return {**raw, "chart": {**chart, **{k: analysis[k] for k in _EVIDENCE if k in analysis}},
            "additional_analysis": extra}
