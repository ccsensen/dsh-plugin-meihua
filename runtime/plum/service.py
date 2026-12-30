"""Local implementations shared by the native plugin and stdio MCP."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from uuid import uuid4

from . import horary_timing, knowledge, meihua, meihua_analysis, reply, rules
from .meihua import MeihuaError
from .store import dump


MESSAGE_SCHEMA = "hecrs-meihua-message-v1"


def merge_timing(params, source, timing, quotes):
    if "timing" in params:
        patch = params["timing"]
        quote = rules.validate_timing(patch, source, quotes)
        if quote and quote not in quotes:
            quotes = [*quotes, quote]
        timing = horary_timing.merge_input(timing, patch)
    return timing, quotes


def view(data, scope, timing, params, source=None):
    stored = {"additional_analysis": data.get("additional_analysis"),
              "context_json": dump({"matter_scope": scope}), "timing_input": timing}
    result = rules._cast_response(data, stored, timing_source=source, **rules._view_options(params))
    conclusion = reply.scene_conclusion({"results": [result]})
    if conclusion:
        result["scene_conclusion"] = conclusion
    return result


def follow_up(store, data, params, source):
    scope, timing, quotes = store.context(data["cast_id"])
    if "timing" in params:
        timing, quotes = merge_timing(params, source, timing, quotes)
        store.update_timing(data["cast_id"], timing, quotes)
    return view(data, scope, timing, params, source)


def host_time_rows(actual, hints, windows):
    # Build selection inputs only. Host and plugin calendar builds may have
    # different bucket hashes even for the same place, interval and solar term.
    facts, basis = actual["calendar_facts"], actual["time_basis"]
    for hint in hints:
        if not windows.intersection(hint["windows"]):
            continue
        if hint.get("place") != basis["place"] or hint.get("policy") != basis["policy"]:
            continue
        if not isinstance(hint.get("question"), str) or not isinstance(hint.get("local_date"), str):
            continue
        seq = hint.get("question_seq", 1)
        if type(seq) is not int or seq < 1:
            continue
        same_segment = (hint.get("jie") == facts["absolute"]["jie"]["utc_us"]
                        and hint.get("lunar_base") == facts["lunar_base"])
        saved = {key: hint[key] for key in ("question", "local_date", "addition_strategy", "recast_of")
                 if key in hint}
        saved.update(method="time", question_seq=seq, hour_bucket=actual["hour_bucket"],
                     reuse_segment=actual["reuse_segment"] if same_segment else None)
        yield {"cast_id": hint["cast_id"], "input": saved}


def cast(store, params, source, message, host_history=False):
    if not source.strip():
        raise MeihuaError("缺少用户原话，无法核对起卦请求。", "SOURCE_REQUIRED")
    actual, context = rules.prepare(params, source, datetime.now(timezone.utc))
    scope = context["matter_scope"]
    current = store.charts("message", message)
    is_time = actual["method"] == "time"
    if is_time:
        retained = store.charts("bucket", actual["hour_bucket"])
        host_ids = set()
        if host_history:
            facts = actual["calendar_facts"]
            windows = {f"{start}/{end}" for start, end in facts["hour_window"]["utc_intervals"]
                       if start <= facts["utc_us"] < end}
            if host_history is True:
                raise MeihuaError("核对本时辰的历史记录。", "CHECK_HOST_HOUR",
                                  details={"windows": sorted(windows), "local": bool(retained)})
            local_ids = {row["cast_id"] for row in retained}
            for row in host_time_rows(actual, host_history, windows):
                if row["cast_id"] not in local_ids:
                    retained.append(row)
                    host_ids.add(row["cast_id"])
        existing = rules.select_time_cast(
            actual, retained,
            sequence_explicit="question_seq" in params,
            request_recast=rules._requested_recast(params, source))
        if (existing and existing["cast_id"] in host_ids) or actual.get("recast_of") in host_ids:
            # Only the original service can authorize and update a host chart.
            raise MeihuaError("由原服务核对历史卦盘。", "USE_HOST_CAST")
    elif "question_scene" in params or "include_hour" in params:
        existing = rules.same_numbers(current, actual, params, source)
    else:
        existing = None
    if existing:
        return follow_up(store, existing, params, source)
    if len(current) >= 16:
        raise MeihuaError("本消息起卦次数已达上限", "CAST_LIMIT")
    if scope == "life_general" and any(store.context(row["cast_id"])[0] == scope for row in current):
        raise MeihuaError("本轮泛问已起盘，请读取原盘。", "HORARY_LIFE_GENERAL_LIMIT")
    matter = meihua.matter_key(actual["question"])
    timing, quotes = merge_timing(params, source, *store.previous(matter))
    data = {"cast_id": "mh_" + uuid4().hex, "message_id": message, "rule_version": meihua.RULE_VERSION,
            "cast_at": actual["time_basis"]["civil_datetime"], "input": actual,
            "chart": meihua._calculate(actual), "clock_basis": actual["clock_basis"]}
    restriction = rules.timing_restriction(source, timing)
    if restriction:
        data["timing_restriction"] = restriction
    if is_time:
        data.update(question_seq=actual["question_seq"], seq_formula=actual["seq_formula"],
                    seq_formula_basis=meihua.SEQ_FORMULA_BASIS)
    data["additional_analysis"] = meihua_analysis.collect(
        data, source=source, review=lambda: rules._review_report(params, source), timing=timing)
    data = meihua_analysis.original(data)
    store.add(data, matter, scope, timing, quotes)
    return view(data, scope, timing, params, source)


def cast_binding(request):
    # The database is profile-scoped. Bind retries to one message and one
    # host call, not just to identical numbers, questions or clock times.
    call_id = request.get("call_id")
    if call_id is not None and (not isinstance(call_id, str) or not 1 <= len(call_id) <= 200):
        raise MeihuaError("工具调用编号无效")
    if call_id is None and not request["profile"].startswith("mcp/"):
        return None, None
    params = json.dumps(request["args"], ensure_ascii=False, sort_keys=True, allow_nan=False)
    fingerprint = sha256(params.encode()).hexdigest()
    # MCP supplies turn_id instead of a host call ID. Without turn_id its
    # message is unique. Distinct requests within a turn must stay independent.
    identity = ["dsh", call_id] if call_id else ["mcp", fingerprint, request["source"]]
    key = dump(["cast", request["message"], identity])
    return "mr_" + sha256(key.encode()).hexdigest()[:32], fingerprint


def execute(store, request):
    op = request["operation"]
    args = request["args"]
    source = request["source"]
    if op == "result_read":
        return {"ok": True, "data": store.restore(args["record_id"]), "record_id": args["record_id"]}
    if op == "cast":
        # open_store holds BEGIN IMMEDIATE through lookup, cast and snapshot.
        record, fingerprint = cast_binding(request)
        data = store.restore(record, fingerprint=fingerprint) if record else None
        if data is None:
            data = cast(store, args, source, request["message"], request.get("host_history", False))
            record = store.snapshot(data, record=record, fingerprint=fingerprint)
        return {"ok": True, "data": data, "record_id": record}
    elif op == "read":
        rules.validate_read(args)
        if "timing" in args and not args.get("cast_id"):
            raise MeihuaError("追问应期须指定 cast_id")
        data = {
            "schema_version": MESSAGE_SCHEMA,
            "results": [follow_up(store, row, args, source) for row in store.by_message(args)],
        }
    elif op in ("evidence", "check_reply"):
        if not args.get("cast_id") or not args.get("message_id"):
            raise MeihuaError("请提供同一张原盘的两个编号")
        row, = store.by_message(args)
        reference = {key: row[key] for key in ("message_id", "cast_id")}
        if op == "evidence":
            keys = knowledge.RULE_LINKS.get(args["rule"])
            if not keys:
                raise MeihuaError("无此规则的原文资料")
            return {"ok": True, "data": {**reference, "matter": row["input"]["question"],
                    "method": row["input"]["method"], "rule": args["rule"],
                    "materials": [knowledge.passage(key) for key in keys],
                    "scope": "仅作取法参考，核对本盘起卦方式和适用条件。不得据此推定现实结果。"}}
        envelope = {"results": [follow_up(store, row, {}, source)]}
        text = reply.checked_chart_terms(args["text"], envelope, source)
        text = reply.checked_timing(text, reply.timing_boundary(source, envelope), source)
        text = reply.conditional_reply(text, reply.scene_conclusion(envelope))
        return {"ok": True, "data": {**reference, "text": text, "changed": text != args["text"]}}
    else:
        raise MeihuaError("未知工具")
    return {"ok": True, "data": data, "record_id": store.snapshot(data)}
