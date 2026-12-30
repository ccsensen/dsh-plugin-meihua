"""Meihua rules independent of transport and persistence."""
from datetime import datetime
import json
import logging
import re

from . import meihua, meihua_analysis, horary_timing, scope
from .scene_rules import SCENES
from .horary_timing.meihua import timing_restriction
from .meihua_pair import AmbiguousPair, explicit_pair, requested_hour
from .meihua_triplet import AmbiguousTriplet, explicit_triplet
logger = logging.getLogger(__name__)
_UNSET = object()

def _requested_recast(params, turn_message):
    # Require an explicit change in the user's words, never infer it from a new sequence.
    quote = params.get('user_request_quote')
    if 'addition_strategy' not in params or not isinstance(quote, str) or not quote or quote not in turn_message:
        return False
    # Check the full message so quoting just “重新起卦” cannot drop “不要”.
    if re.search(r'(?:不要|无需|不必|不用|别|不想|不需要)\s*(?:再|给我|帮我|为我|去|进行|[，,\s])*(?:重|另|起卦|算一)', turn_message):
        return False
    return bool(re.search(r'重新起|重起|再起|另起|重算|重新算|再算一|另算|重新排盘', quote))

def select_time_cast(actual, retained, *, sequence_explicit, request_recast=False):
    """Reuse the same matter in this slot, or validate an explicitly chosen next number."""
    slot = actual['hour_bucket']
    seq = actual['question_seq']
    matter = meihua.matter_key(actual['question'])
    existing = {}
    matches = []
    prior_numbers = []
    for raw in retained:
        saved = raw.get('input') or {}
        if saved.get('method') != 'time':
            continue
        if (saved.get('hour_bucket') != slot or raw['cast_id'] in existing
                or (not horary_timing.flag('MEIHUA_ZI_HOUR_ROLLOVER')
                    and saved['local_date'][:10] != actual['local_date'][:10])):
            continue
        saved_seq = saved.get('question_seq', 1)
        saved_matter = saved.get('question')
        if saved.get('reuse_segment') == actual['reuse_segment'] and meihua.matter_key(saved_matter) == matter:
            matches.append((saved_seq, raw))
        if meihua.matter_key(saved_matter) == matter:
            prior_numbers.append(saved_seq)
        existing[raw['cast_id']] = {'question_seq': saved_seq, 'matter': saved_matter}

    by_number = {cast['question_seq']: cast for cast in existing.values()}
    casts = [by_number[n] for n in sorted(by_number)]
    next_seq = casts[-1]['question_seq'] + 1 if casts else 1
    recast = False
    if matches:
        # Keep first-match semantics for legacy charts. Only explicit recasts supersede them.
        recasts = [item for item in matches if item[1]['input'].get('recast_of')]
        latest = max(recasts, key=lambda item: item[0])[1] if recasts else matches[0][1]
        old = latest['input']
        recast = request_recast and old.get('addition_strategy', 'question_seq') != actual.get('addition_strategy', 'question_seq')
        if not recast:
            if not sequence_explicit or seq == next_seq:
                return latest
            for number, raw in matches:
                if number == seq:
                    return raw
        else:
            actual['recast_of'] = latest['cast_id']
    if not recast and prior_numbers and (not sequence_explicit or seq in prior_numbers or seq == next_seq):
        # The same matter retains its allocated number, but needs a fresh
        # chart if its lunar date or solar month has changed.
        actual['question_seq'] = seq if seq in prior_numbers else min(prior_numbers)
        if actual.get('addition_strategy') == 'question_seq':
            detail = meihua.resolve_addition(actual, actual['question_seq'])
            actual.update(addition_detail=detail, addition_value=detail['value'])
        return None
    limit = meihua.MAX_QUESTION_SEQ
    if horary_timing.flag('MEIHUA_SEQ_LIMIT') and max(seq, next_seq, len(casts) + 1) > limit:
        raise meihua.MeihuaError(
            '同一账户同一时辰最多八问。请到下一个时辰再起，或用用户亲口报的数、外应起卦。不得自行造数。',
            'QUESTION_SEQ_LIMIT', 409, details={'max_question_seq': limit},
        )
    details = {'existing_casts': casts, 'next_question_seq': next_seq}
    guidance = '请读取原盘，或用 next_question_seq 明确为本事项新起一卦。'
    if recast and not sequence_explicit:
        raise meihua.MeihuaError('换法重起须使用下一序号。', 'QUESTION_SEQ_REQUIRED', 409, details=details)
    if not sequence_explicit and casts:
        raise meihua.MeihuaError('本时辰已有其他事项的时间卦。' + guidance,
                                 'QUESTION_SEQ_REQUIRED', 409, details=details)
    if sequence_explicit:
        if any(cast['question_seq'] == seq for cast in casts):
            raise meihua.MeihuaError('该 question_seq 已用于其他事项。' + guidance,
                                     'QUESTION_SEQ_TAKEN', 409, details=details)
        if seq != next_seq:
            raise meihua.MeihuaError(f'同一当地时辰的新卦 question_seq 必须为 {next_seq}')
    return None

def _legacy_number_details(chart, actual):
    """Project the recorded dividend on pre-detail charts without recasting them."""
    chart = meihua.with_pair_details(chart, actual)
    meta = chart.get("castMeta") or {}
    resolved = meta.get("resolvedNumbers") or {}
    if not resolved or "movingCalculation" in resolved:
        return chart
    method = meta.get("method", actual.get("method"))
    labels = {"number_pair": "两数之和", "number_triplet": "三数之和",
              "time": "日期加数、序号加数与时数之和"}
    if method not in labels:
        return chart
    dividend = resolved.get("total")
    if method == "number_pair" and resolved.get("hour"):
        labels[method] = "两数与时辰数之和"
    if method == "number_triplet":
        numbers = meta.get("inputSnapshot", {}).get("numbers", actual.get("numbers"))
        if not isinstance(numbers, list) or len(numbers) != 3:
            return chart
        dividend = numbers[2]
    if type(dividend) is not int or dividend <= 0 or (dividend % 6 or 6) != resolved.get("moving"):
        return chart
    details = dict(dividend=dividend, divisor=6, remainder=dividend % 6, zeroMeans=6)
    return {**chart, "castMeta": {**meta, "resolvedNumbers": {
        **resolved, "movingCalculation": details, "totalMeaning": labels[method]}}}

def _view_options(params):
    return {key: params[key] for key in ("include_day_analysis", "question_scene", "effort_role") if key in params}

def _cast_response(data, stored=None, *, timing=_UNSET, timing_source=None, include_day_analysis=None,
                   question_scene=None, effort_role=None):
    stored = stored or {}
    context = json.loads(stored.get('context_json') or '{}')
    context['matter'] = (data.get('input') or {}).get('question')
    response = {**data, **scope.answer_scope_fields(context), **scope.presentation_fields(context)}
    if isinstance(data.get("chart"), dict):
        response["chart"] = _legacy_number_details(data["chart"], data.get("input") or {})
    # Old rows may contain a materialized table predating quote verification.
    response.pop('timing_candidates', None)
    response.pop('timing_candidate_pool', None)
    if timing is _UNSET:
        timing = stored.get('timing_input')
    # MH9 may infer a different scale for the whole number. The original
    # table and pool must both use the caller's unmodified legacy inputs.
    legacy_timing = timing
    if isinstance(timing, dict) and "whole_number" in timing:
        legacy_timing = {key: value for key, value in timing.items() if key != "whole_number"}
    extra = meihua_analysis.collect(
        data, stored=stored.get("additional_analysis"), timing=timing, timing_source=timing_source,
        question_scene=question_scene,
        effort_role=effort_role, include_day_analysis=include_day_analysis)
    response["additional_analysis"] = extra
    candidates = _timing_candidates(data, legacy_timing)
    if candidates is not None:
        response['timing_candidates'] = candidates
        if horary_timing.enabled("meihua"):
            pool = _product_pool(data, legacy_timing)
            if pool is not None:
                response['timing_candidate_pool'] = pool
    # An explicitly requested analysis view can be displayed alongside the
    # original. Never replace an existing chart or republish it to storage.
    chart = response.get("chart")
    if isinstance(chart, dict):
        analysis = extra["analysis"]
        actual = data.get("input") or {}
        if question_scene or actual.get("question_scene") or chart.get("sceneAnalysis"):
            if analysis.get("sceneAnalysis"):
                chart = {**chart, "sceneAnalysis": analysis["sceneAnalysis"]}
        if include_day_analysis is False:
            chart = {k: v for k, v in chart.items() if k != "dayAnalysis"}
        elif analysis.get("dayAnalysis"):
            chart = {**chart, "dayAnalysis": analysis["dayAnalysis"]}
        response["chart"] = chart
    return response


def _cast_instant(data):
    actual = data.get('input') or {}
    if actual.get('time_basis') and actual.get('clock_basis'):
        instant = datetime.fromisoformat(actual['time_basis']['instant_utc'])
        offset = datetime.fromisoformat('2000-01-01T00:00' + actual['clock_basis']['utc_offset']).tzinfo
        return instant.astimezone(offset)
    return datetime.fromisoformat(data.get('cast_at'))

def _product_pool(data, timing):
    from plum.timing_rows import candidate_pool, target_from_timing
    try:
        cast_at = _cast_instant(data)
        if cast_at is None or not isinstance(data.get('chart'), dict):
            return None
        return candidate_pool(data['chart'], cast_at, target_from_timing(timing if isinstance(timing, dict) else None))
    except Exception as exc:  # the pool is additive; the near-matter table stands without it
        logger.warning('Meihua candidate pool derivation failed: %s', type(exc).__name__)
        return None

def _timing_candidates(data, timing):
    try:
        actual = data.get('input') or {}
        if actual.get('time_basis') and actual.get('clock_basis'):
            instant = datetime.fromisoformat(actual['time_basis']['instant_utc'])
            offset = datetime.fromisoformat('2000-01-01T00:00' + actual['clock_basis']['utc_offset']).tzinfo
            place = actual['time_basis'].get('place')
            cast_at = instant.astimezone(meihua.zone_for(place) if place else offset)
        else:
            cast_at = datetime.fromisoformat(data.get('cast_at'))
        if cast_at is None or not isinstance(data.get('chart'), dict):
            return None
        return horary_timing.build('meihua', data['chart'], cast_at, timing)
    except Exception as exc:
        raise meihua.MeihuaError('应期计算未完成，请核对输入。', 'TIMING_FAILED') from exc

def _number_recast_requested(turn_message):
    return (re.search(r"重新起卦|重起一?卦|再起一?卦|另起一?卦|重新算", turn_message)
            and not re.search(r"(?:不要|无需|不必|不用|别|不想|不需要)\s*(?:再|重新|重|另)", turn_message))

def _validate_triplet(params, turn_message):
    # Check the source even if the model chose the wrong method or dropped a number.
    try:
        expected = explicit_triplet(turn_message)
    except AmbiguousTriplet as exc:
        raise meihua.MeihuaError(
            "无法确定唯一的三数报数，请先确认最终三个数字及顺序，本次未起卦。",
            "TRIPLET_NUMBERS_AMBIGUOUS") from exc
    if expected is not None and (params.get("method") != "number_triplet" or params.get("numbers") != expected):
        raise meihua.MeihuaError(
            f"三数起卦与用户最终报数不符，请按原顺序传入 method=number_triplet、numbers={expected}，本次未起卦。",
            "TRIPLET_NUMBERS_MISMATCH", details={"expected_numbers": expected})

def _validate_pair(params, turn_message):
    """Reject contradictory tool inputs before looking up or creating any new chart."""
    try:
        expected = explicit_pair(turn_message, strict=True)
    except AmbiguousPair as exc:
        raise meihua.MeihuaError(str(exc), "PAIR_NUMBERS_AMBIGUOUS") from exc
    if expected is not None and params.get("numbers") != expected:
        raise meihua.MeihuaError(
            f"两数起卦与用户最终报数不符，请按原顺序传入 numbers={expected}，本次未起卦。",
            "PAIR_NUMBERS_MISMATCH", details={"expected_numbers": expected})
    # Fresh, explicit pairs default to no hour. A comparison permits both modes,
    # and a follow-up or explicit recast can retain the previous chart's method.
    default = False if expected is not None and not _number_recast_requested(turn_message) else None
    try:
        hour = requested_hour(turn_message, default=default)
    except AmbiguousPair as exc:
        raise meihua.MeihuaError(str(exc), "PAIR_HOUR_AMBIGUOUS") from exc
    if hour is not None and "include_hour" in params and params["include_hour"] != hour:
        raise meihua.MeihuaError(
            f"时辰取法与用户要求不符，请传入 include_hour={str(hour).lower()}，本次未起卦。",
            "PAIR_HOUR_MISMATCH", details={"expected_include_hour": hour})
    return expected, hour


def _review_report(params, source):
    """Surface discrepancies in legacy calls without substituting a different cast."""
    try:
        if params.get("method") == "number_pair":
            _, hour = _validate_pair(params, source)
            if hour and "include_hour" not in params:
                return {"code": "PAIR_HOUR_REQUESTED", "expected_include_hour": True}
        _validate_triplet(params, source)
    except meihua.MeihuaError as exc:
        return {"code": exc.code, **exc.details}
    return None


def validate_timing(timing, turn_message, history):
    try:
        quote = scope.normalize_timing_quote(timing, 'meihua')
    except horary_timing.TimingInputError as exc:
        raise meihua.MeihuaError(exc.args[0], 'INVALID_TIMING_INPUT', 400) from exc
    whole = timing.get("whole_number") if isinstance(timing, dict) else None
    if whole and (not isinstance(turn_message, str) or whole["quote"].strip() not in turn_message):
        raise meihua.MeihuaError("全卦数尺度依据须逐字摘录本轮用户原话", "TIMING_QUOTE_NOT_FOUND", 400)
    if whole:
        from .horary_timing.meihua import requested_units
        if requested_units(turn_message) != requested_units(whole["quote"]):
            raise meihua.MeihuaError("全卦数原话须包含本轮指定的时间单位", "TIMING_QUOTE_NOT_FOUND", 400)
    if quote is None or (isinstance(turn_message, str) and quote in turn_message):
        return quote
    if any(quote in item for item in history):
        return quote
    raise meihua.MeihuaError(scope.TIMING_QUOTE_ERROR, 'TIMING_QUOTE_NOT_FOUND', 400)


def prepare(params, turn_message, now):
    context = {key: params[key] for key in ('matter_scope', 'user_request_quote') if key in params}
    code = scope.horary_scope_error(context, turn_message,
                                     allow_life_general=True)
    if code:
        description, status = scope.HORARY_SCOPE_ERRORS[code]
        raise meihua.MeihuaError(description, code, status)
    # A plain request must retain its original question, numbers and hour
    # convention. Only explicitly supplied new options affect calculation.
    if context["matter_scope"] == "specific_matter" and "question_scene" in params:
        scene = meihua.explicit_scene(turn_message)
        if scene and params.get("question_scene") != scene:
            raise meihua.MeihuaError(f'问事场景与用户原文不符，请按主要目的填写 question_scene={scene}')
        if isinstance(params.get("question"), str) and params["question"].strip() in SCENES:
            params = {k: v for k, v in params.items() if k != "question"}
        role = meihua.explicit_effort_role(turn_message)
        if role:
            if params.get("effort_role", role) != role:
                raise meihua.MeihuaError(f'付出角色与用户原文不符，请保留原参数并改为 effort_role={role}')
            params = {**params, "effort_role": role}
    if "include_hour" in params:
        _validate_pair(params, turn_message)
    if "question_scene" in params:
        _validate_triplet(params, turn_message)
    actual = meihua.normalize({key: value for key, value in params.items() if key not in context and key != 'timing'},
                              turn_message[:5000], now)
    return actual, context


def same_numbers(retained, actual, params, turn_message):
    if _number_recast_requested(turn_message):
        return None
    for data in retained:
        old = data["input"]
        if meihua.matter_key(old.get("question")) != meihua.matter_key(actual["question"]):
            continue
        if (old.get("method") in {"number_pair", "number_triplet"}
                and "number_triplet" in (old["method"], actual["method"])
                and old.get("numbers") != actual["numbers"]):
            raise meihua.MeihuaError(
                "同轮同一事项已有不同报数的卦盘，请核对原盘或请用户明确更正后再起卦。",
                "TRIPLET_NUMBERS_CONFLICT", 409, details={"cast_id": data["cast_id"]})
        if (old.get("method") == actual["method"] and old.get("numbers") == actual["numbers"]
                and old.get("hour_bucket") == actual["hour_bucket"]
                and old.get("include_hour", False) == actual.get("include_hour", False)
                and all(old.get(key) == actual.get(key) for key in ("question_scene", "effort_role"))
                and old.get("reuse_segment") == actual["reuse_segment"]
                and (not params.get("date") or old["time_basis"]["instant_utc"] == actual["time_basis"]["instant_utc"])):
            return data
    return None


def validate_read(params):
    if not isinstance(params, dict) or set(params) - {'message_id', 'cast_id', 'timing', 'include_day_analysis', 'question_scene', 'effort_role'}:
        raise meihua.MeihuaError('历史读取参数不合法')
    if not isinstance(params.get("include_day_analysis", False), bool):
        raise meihua.MeihuaError("include_day_analysis 必须是布尔值")
    meihua.validate_scene(params)
    message_id, cast_id = params.get('message_id'), params.get('cast_id')
    if not isinstance(message_id, str) or not 1 <= len(message_id) <= 200 or (cast_id is not None and (not isinstance(cast_id, str) or not 1 <= len(cast_id) <= 200)):
        raise meihua.MeihuaError('历史编号不合法')
    if "question_scene" in params and cast_id is None:
        raise meihua.MeihuaError("指定问事场景时须填写原盘 cast_id")
