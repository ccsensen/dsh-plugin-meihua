"""Native Meihua tool facts, linked to independently retained user records."""
from __future__ import annotations

from .assets import load_json, reading_copy

from datetime import datetime, timedelta
import json
import logging
import os
import re
from pathlib import Path
import subprocess
import unicodedata
from zoneinfo import ZoneInfo

from plum.calendar_facts import CalendarError, content_id, project
from plum.calendar_facts.common import utc
from plum.horary_clock import zone_for
from plum.scene_rules import EFFORT_ROLES, SCENES, analyze_scene
from . import meihua_day
from .meihua_pair import with_pair_details
from .cast_clock import resolve_cast_clock, cast_error_details
from plum.child_process_env import node_calculation_env

_COPY = reading_copy("calendar")

ROOT = Path(__file__).resolve().parents[1]
_CLOCK_POLICY = load_json("annotations/timing.json")["clock_policy"]
RUNTIME = ROOT / "engine/runner.mjs"
RULE_VERSION = "hecrs-meihua.calendar-v2"
# Existing SQLite time casts use this tag in both hour_bucket and reuse_segment.
# Restoring the public rule label must not reset their sequence or duplicate them.
_HOUR_BUCKET_VERSION = "meihua.calendar-v2"
METHODS = {"time", "number_pair", "number_triplet"}
ZONE = ZoneInfo("Asia/Shanghai")
DEFAULT_SEQ_FORMULA = "all"
SEQ_FORMULAS = {"all", "lower_and_line"}
SEQ_FORMULA_BASIS = "平台约定，未见出处"
MAX_QUESTION_SEQ = 8

SEQ_FORMULA = os.getenv("MEIHUA_SEQ_FORMULA", DEFAULT_SEQ_FORMULA)
if SEQ_FORMULA not in SEQ_FORMULAS:
    raise RuntimeError(f"Invalid MEIHUA_SEQ_FORMULA; expected one of: {', '.join(sorted(SEQ_FORMULAS))}")


class MeihuaError(ValueError):
    def __init__(self, message, code="INVALID_INPUT", status=422, *, details=None):
        super().__init__(message)
        self.code, self.status = code, status
        self.details = details or {}


ADDITION_FIELDS = {"addition_strategy", "surname", "surname_strokes", "custom_number"}
# 常用简体字书写笔画。只收录已知姓氏，不推断生僻字或繁体异体。
SURNAME_STROKES = {
    "王": 4, "李": 7, "张": 7, "刘": 6, "陈": 7, "杨": 7, "黄": 11,
    "赵": 9, "吴": 7, "周": 8, "徐": 10, "孙": 6, "马": 3, "朱": 6,
    "胡": 9, "郭": 10, "何": 7, "林": 8, "罗": 8, "高": 10, "郑": 8,
    "谢": 12, "韩": 12, "唐": 10, "宋": 7, "潘": 15, "方": 4, "白": 5,
    "欧阳": 14, "司马": 8, "上官": 11, "诸葛": 22,
}


def resolve_addition(params, question_seq):
    """Return the applied number and its provenance, independent of the sequence key."""
    strategy = params.get("addition_strategy", "question_seq")
    if strategy not in ("question_seq", "none", "surname_strokes", "custom_number"):
        raise MeihuaError("不支持的起卦加数策略")
    surname = params.get("surname")
    strokes = params.get("surname_strokes")
    number = params.get("custom_number")
    if strategy != "surname_strokes" and (surname is not None or strokes is not None):
        raise MeihuaError("姓氏和笔画仅适用于 surname_strokes")
    if strategy != "custom_number" and number is not None:
        raise MeihuaError("自定义加数仅适用于 custom_number")
    if strategy == "surname_strokes":
        if surname is not None and (not isinstance(surname, str) or not 1 <= len(surname.strip()) <= 8
                                    or not surname.strip().isalpha()):
            raise MeihuaError("请提供有效姓氏")
        if strokes is None:
            strokes = SURNAME_STROKES.get((surname or "").strip())
            if strokes is None:
                raise MeihuaError("本地字典未收录该姓氏，请用户提供总笔画数", "SURNAME_STROKES_REQUIRED")
            source = "simplified_dictionary"
        else:
            source = "user_provided"
        if type(strokes) is not int or not 1 <= strokes <= 1000:
            raise MeihuaError("姓氏总笔画数须为 1 至 1000 的整数")
        value = strokes
    elif strategy == "custom_number":
        if type(number) is not int or not 1 <= number <= 10**12:
            raise MeihuaError("自定义加数须为 1 至 10^12 的整数")
        value, source = number, "user_provided"
    elif strategy == "none":
        value, source = 0, "none"
    else:
        value, source = question_seq - 1, "question_seq_minus_one"
    return {"strategy": strategy, "value": value, "source": source}


def matter_key(question):
    if not isinstance(question, str):
        return None
    chars = []
    for char in question:
        parts = unicodedata.decomposition(char).split()
        if parts and parts[0] in {"<wide>", "<narrow>"}:
            char = chr(int(parts[1], 16))
        chars.append(char)
    # Recompose width-converted kana and keep word boundaries when folding spaces.
    return " ".join(unicodedata.normalize("NFC", "".join(chars)).split())


CALENDAR_POLICY = os.getenv("MEIHUA_CALENDAR_POLICY", "meihua_zi")
if CALENDAR_POLICY not in {"meihua", "meihua_zi"}:
    raise RuntimeError("MEIHUA_CALENDAR_POLICY must be meihua or meihua_zi")


def explicit_scene(message):
    """Only resolve unambiguous goals in the original user turn, never a model paraphrase."""
    text = re.sub(r"\s+", "", message)
    if re.search(r"不问|不是问|别看|不看|分别问|分别看|只问", text):
        return None
    goals = {
        "求财": r"回款|应收款|尾款|催款|还款|到账|盈利|收款",
        "感情": r"要求复合|能否复合|感情修复|关系能否缓和|感情能否缓和",
        "失物": r"丢了.{0,10}找|寻物|失物|(?:门卡|钱包|钥匙|证件).{0,6}找回",
        "学业": r"复习能否见效|备考|考试能否通过|能否考上",
        "出行": r"安排出行|行程是否顺利|出行能否顺利",
        "事业": r"面试(?:能否|是否|结果|和岗位)|能否通过面试|能否晋升|能否找到工作|"
                r"合作(?:能否|是否)(?:顺利)?(?:达成|签约|成功)|签合作协议|退出合作|能否签约",
    }
    matches = [scene for scene, pattern in goals.items() if re.search(pattern, text)]
    if matches:
        return matches[0] if len(matches) == 1 else None
    if re.search(r"合作|面试|求职|感情|考试|出行|学业|求财", text):
        return None
    if re.search(r"(?:计划|方案|谋划)(?:能否|是否|能不能)(?:顺利)?(?:落实|落地|实施|推进)", text):
        return "求谋"
    return None


_EFFORT_STATEMENTS = {
    "自主安排": r"自主安排(?:(?:的)?(?:付出|投入|练习|加练)|的?$)|主动投入|自愿(?:投入|加练|练习)",
    "必要承担": r"必要承担|必要成本|必须承担的?(?:成本|费用|义务)|履行必要义务",
    "被动承受": r"被动承受|被动损耗|被迫承担额外(?:负担|成本|费用)",
}


def explicit_effort_role(message):
    """Only bind an unambiguous first-person declaration from the actual user turn."""
    text = re.sub(r"[^\S\n]+", "", unicodedata.normalize("NFKC", message))
    if re.search(r"代问|[替帮].{1,12}问|如果|假如|假设|还是|或者|分别|既有|一部分|一方面", text):
        return None
    matches = set()
    for clause in re.split(r"[，,。；;！!\n]", text):
        for role, pattern in _EFFORT_STATEMENTS.items():
            if not re.search(pattern, clause):
                continue
            if re.search(r"[不没未非别吗呢?？]|可能|是否|算是|能否|想|应该|算作", clause):
                return None
            if not re.search(rf"(?:我|本人)(?:自己)?(?:是|的|在|属于)?(?:{pattern})", clause):
                return None
            matches.add(role)
    return next(iter(matches)) if len(matches) == 1 else None


def validate_scene(params):
    if "effort_role" in params:
        role = params["effort_role"]
        if not isinstance(role, str) or role not in EFFORT_ROLES or "question_scene" not in params:
            raise MeihuaError("effort_role 须与 question_scene 同传，取值为自主安排、必要承担或被动承受")
    if "question_scene" in params:
        scene = params["question_scene"]
        if not isinstance(scene, str) or scene not in SCENES:
            raise MeihuaError("问事场景须为" + "、".join(SCENES))


def normalize(params, question, now):
    if not isinstance(params, dict):
        raise MeihuaError("起卦参数字段不合法")
    extra = set(params) - ADDITION_FIELDS - {"method", "numbers", "date", "question", "utc_offset", "timezone", "fold", "question_seq", "include_day_analysis", "question_scene", "include_hour", "effort_role"}
    if extra:
        if "subject_label" in extra:
            raise MeihuaError("起卦参数字段不合法，请删除 subject_label，保留有效的 question_scene、effort_role 等原参数重试")
        raise MeihuaError("起卦参数字段不合法")
    if not isinstance(params.get("include_day_analysis", False), bool):
        raise MeihuaError("include_day_analysis 必须是布尔值")
    validate_scene(params)
    method = params.get("method", "time")
    if not isinstance(method, str) or method not in METHODS:
        raise MeihuaError("只支持时间、两数或三数起卦")
    if "include_hour" in params and (method != "number_pair" or not isinstance(params["include_hour"], bool)):
        raise MeihuaError("include_hour 仅支持两数起卦，必须为布尔值")
    q = params.get("question", question)
    if not isinstance(q, str) or not q.strip() or len(q) > 5000:
        raise MeihuaError("问事内容不合法")
    raw = params.get("date")
    try:
        resolved, place, clock_source = resolve_cast_clock(
            raw, params.get("timezone"), params.get("utc_offset"), params.get("fold"), now)
        projection = project(resolved, CALENDAR_POLICY)
    except CalendarError as exc:
        details = cast_error_details(exc)
        raise MeihuaError(str(exc), details={"reason": exc.reason, **details}) from exc
    f = projection["facts"]
    local = datetime.fromisoformat(resolved["civil"])
    jie = f["absolute"]["jie"]
    following = jie["until_us"] < jie["since_us"]
    us = resolved["utc_us"]
    interval = next(pair for pair in f["hour_window"]["utc_intervals"] if pair[0] <= us < pair[1])
    bucket = content_id([place, interval, projection["policy"], resolved["versions"], _HOUR_BUCKET_VERSION])
    rollover = (
        "取数的农历年、月、日与干支日一并在子初（23:00）换到次日。午夜换取数日是另一可配置口径（meihua）。"
        if CALENDAR_POLICY == "meihua_zi" else
        "本盘采用可配置的午夜取数口径（meihua），取数农历年、月、日于午夜换日，干支日仍于子初换日。"
    )
    statement = ("干支日按当地标准时子初换日，节气按绝对瞬间。"
                 + _CLOCK_POLICY + rollover)
    result = {
        "method": method, "question": q.strip(), "date": f["selected_wall"][:19],
        "calendar_facts": f,
        "hour_candidates": [c for c in projection["candidates"] if c["reason"] == "hour_boundary"],
        "clock_basis": {"source": clock_source, "local_wall_clock": local.strftime("%Y-%m-%d %H:%M"),
                        "utc_offset": local.isoformat(timespec="seconds")[19:]},
        "time_basis": {
            "schema_version": "meihua.clock.v3", "input_datetime": raw or local.isoformat(),
            "input_timezone_source": clock_source, "place": place, "policy": CALENDAR_POLICY,
            "resolved_id": resolved["id"], "fold": resolved["fold"],
            "versions": resolved["versions"], "projection_id": projection["id"],
            "lunar_rollover": projection["policy"]["lunar_rollover"],
            "civil_datetime": resolved["civil"], "instant_utc": utc(us).isoformat(),
            "calendar_datetime": f["selected_wall"], "calendar_timezone": "local_standard",
            "geographic_timezone": place.get("timezone"), "dst_seconds": resolved["dst_s"],
            "lunar_base": f["lunar_base"], "lunar": f["lunar"], "statement": statement,
            "nearest_jie": {"name": jie["next_name" if following else "name"],
                            "utc": utc(jie["next_utc_us" if following else "utc_us"]).isoformat(),
                            "distance_us": min(jie["since_us"], jie["until_us"]),
                            "affected_fields": ["月令", "体卦旺衰"]},
        },
        "hour_bucket": bucket,
        "reuse_segment": content_id([bucket, jie["utc_us"], f["lunar_base"]]),
    }
    if params.get("include_day_analysis"):
        result["include_day_analysis"] = True
    if "question_scene" in params:
        result["question_scene"] = params["question_scene"]
        if "effort_role" in params:
            result["effort_role"] = params["effort_role"]
    nearest = result["time_basis"]["nearest_jie"]
    seconds = nearest["distance_us"] // 1_000_000
    span = f"{seconds}秒" if seconds < 60 else f"{seconds//86400}天{seconds//3600%24}小时{seconds//60%60}分"
    stamp = utc(jie["next_utc_us" if following else "utc_us"]) + timedelta(seconds=f["standard_offset_s"])
    side = "前" if following else "后"
    distance = f"在交点{side} {span}" if nearest["distance_us"] else "恰在交点"
    nearest["notice"] = _COPY["term_notice"].format(nearest['name'], stamp.replace(tzinfo=None).isoformat(timespec='seconds'), distance)
    if method == "time":
        if params.get("numbers") is not None:
            raise MeihuaError("时间起卦不使用数字参数")
        # The dialogue selector distinguishes omission using the original request.
        question_seq = params.get("question_seq", 1)
        if type(question_seq) is not int or question_seq < 1:
            raise MeihuaError("question_seq 必须是正整数")
        result.update(local_date=result["date"], question_seq=question_seq, seq_formula=SEQ_FORMULA)
        detail = resolve_addition(params, question_seq)
        result.update(addition_strategy=detail["strategy"], addition_value=detail["value"],
                      addition_detail=detail)
        if detail["strategy"] == "surname_strokes":
            result["surname_strokes"] = detail["value"]
            if params.get("surname"):
                result["surname"] = params["surname"].strip()
        elif detail["strategy"] == "custom_number":
            result["custom_number"] = detail["value"]
        if clock_source == "default_beijing":
            result["time_basis"]["statement"] += "本次未提供 UTC 偏移，按北京时间取数。"
    else:
        if ADDITION_FIELDS.intersection(params):
            raise MeihuaError("只有时间起卦支持加数策略")
        if "question_seq" in params:
            raise MeihuaError("只有时间起卦支持 question_seq")
        numbers = params.get("numbers")
        count = 2 if method == "number_pair" else 3
        if not isinstance(numbers, list) or len(numbers) != count or any(
            type(n) is not int or not 1 <= n <= 10**12 for n in numbers):
            raise MeihuaError(f"{method}需要{count}个1至10^12的正整数")
        result["numbers"] = numbers.copy()
        if params.get("include_hour"):
            result["include_hour"] = True
    return result


def _calculate(params):
    try:
        process = subprocess.run([os.getenv("MEIHUA_NODE", "node"), str(RUNTIME)],
            input=json.dumps(params, ensure_ascii=False), capture_output=True, text=True,
            timeout=30, env=node_calculation_env())
        result = json.loads(process.stdout)
        if process.returncode or result.get("ok") is not True:
            raise RuntimeError("Meihua calculation failed")
        data = result["data"]
        if params.get('time_basis'):
            data['calendarBasis']['timeBasis'] = params['time_basis'].copy()
        # Derivations are optional. A verified engine result remains usable
        # if any individual interpretation is unavailable.
        try:
            if params.get("include_day_analysis"):
                data["dayAnalysis"] = meihua_day.analyze(data)
            if params.get("question_scene"):
                data["sceneAnalysis"] = analyze_scene(data, params["question_scene"], params.get("effort_role"))
            return with_pair_details(data, params)
        except Exception:
            logging.getLogger(__name__).warning("Meihua optional analysis unavailable", exc_info=True)
            return data
    except (OSError, ValueError, subprocess.TimeoutExpired, KeyError) as exc:
        raise RuntimeError("Meihua runtime unavailable") from exc
