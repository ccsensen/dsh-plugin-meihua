"""两数起卦的原文核对与展示字段。历史卦只读已存取数。"""

from collections import Counter
import re
import unicodedata


# Bind numbers to the user's cast instruction, never to the model's paraphrase.
_CORRECTION = r"(?:改报|改用|换[成为]|(?:更正|纠正|修正|修改|调整|变更|改)[为成到回]?)"
_NEGATIVE = r"(?:不要|无需|不用|不必|不需要|不想|别|不|勿)"
_NEGATED_EDIT = re.compile(rf"{_NEGATIVE}\s*(?:再\s*)?(?:把|将)?\s*$")
_UNIT = r"(?:[年月日号点分秒元万亿%块]|时(?!辰))"
_PAIR = re.compile(
    rf"(?:(?P<change>{_CORRECTION})\s*(?:报数?|用)?|"
    r"(?P<lead>(?<![汇申财])报(?:数|两个数(?:字)?|两数)?|两数(?:起卦)?|用|以|取)|"
    r"(?P<group>第[一二三四五六七八九十\d]+组)|"
    r"(?P<alternative>或者?|还是|,|、))"
    r"\s*(?:是|为|分别是|分别为)?\s*:?\s*[\[(]?\s*"
    r"(?P<a>[0-9]{1,13})(?:\s*(?:和|与|及|、|,)\s*|\s+)(?P<b>[0-9]{1,13})"
    rf"(?!\d|[.:/-]\s*\d|\s*{_UNIT})"
    r"\s*[\])]?\s*(?P<cast>(?:这两个数|这两数)?(?:来)?(?:报数|起卦|起一卦))?"
)
# Read edits and complete pairs in source order. A positioned edit takes precedence
# over the embedded “改为…”, while a full replacement takes precedence over a bare edit.
_NUMBER_EVENT = re.compile(
    r"(?P<index>第\s*[一二12]|[前后]一?)\s*(?:个(?:数字?)?|数字?|位)\s*"
    r"(?:(?:由|从)\s*(?P<old>[0-9]{1,13})\s*)?"
    rf"(?P<negated>{_NEGATIVE})?\s*(?:再|请)?\s*{_CORRECTION}\s*:?\s*(?P<value>[0-9]*)"
    rf"|{_PAIR.pattern}"
    rf"|(?P<bare>{_CORRECTION})\s*:?\s*(?=[0-9零一二三四五六七八九十])"
)
# A comma followed by a date, clock or amount need not introduce a third operand.
_EXTRA_NUMBER = re.compile(r"(?:\s*[,、和与及]|或者?|还是|\s+)\s*(?=\d)")
_BACKGROUND = re.compile(
    rf"\d+(?:\.\d+)?\s*(?:{_UNIT}|" r":\d{2}|[-/.]\d{1,2}[-/.]\d{1,2})"
)
_LAST_PAIR = re.compile(r"以最后(?:一次|一组|一对)(?:的)?(?:报数|数字|两数)?为准")


class AmbiguousPair(ValueError):
    """An explicit cast instruction needs clarification before it can be used."""


def _select_pair(pairs, suffix):
    if not pairs or (len(set(pairs)) > 1 and not _LAST_PAIR.search(suffix)):
        raise AmbiguousPair("无法确定要更正或使用的报数，请先确认两个数及顺序。")
    return list(pairs[-1])


def _apply_edit(pair, match):
    text = match.string
    index = 0 if re.match(r"前|第\s*[一1]", match["index"]) else 1
    if match["old"] and int(match["old"]) != pair[index]:
        raise AmbiguousPair("更正前的数字与原报数不符，请先确认最终的两个数。")
    value = match["value"]
    extra = _EXTRA_NUMBER.match(text, match.end())
    if (not value or len(value) > 13 or not 1 <= int(value) <= 10**12
            or _BACKGROUND.match(text, match.start("value"))
            or re.match(r"[./:-]\d", text[match.end():match.end() + 2])
            or (extra and not _BACKGROUND.match(text, extra.end()))):
        raise AmbiguousPair("未能确定唯一的更正值，请先确认最终的两个数。")
    pair[index] = int(value)
    return tuple(pair)


def _resolve_numbers(text):
    pairs = []
    previous_end = 0
    for match in _NUMBER_EVENT.finditer(text):
        if match["index"] or match["bare"] or match["change"]:
            if match["negated"] or _NEGATED_EDIT.search(text, previous_end, match.start()):
                continue
        if match["bare"]:
            if pairs and not _BACKGROUND.match(text, match.end()):
                raise AmbiguousPair("未说明更正哪一个数，请先确认最终的两个数及顺序。")
            continue
        if match["index"]:
            pair = _select_pair(pairs, text[previous_end:match.start()])
            pairs = [_apply_edit(pair, match)]
            previous_end = match.end()
            continue
        if match["alternative"] and (not pairs or text[previous_end:match.start()].strip(" ,、")):
            continue
        if match["lead"] in ("用", "以", "取") and not match["cast"]:
            continue
        if match["group"] and not pairs and not re.search(r"起卦|报数", text):
            continue
        if match["change"]:
            pairs.clear()
        pairs.append((int(match["a"]), int(match["b"])))
        previous_end = match.end()
        extra = _EXTRA_NUMBER.match(text, match.end("b"))
        if extra and not _BACKGROUND.match(text, extra.end()) and not _PAIR.match(text, match.end()):
            raise AmbiguousPair("报数多于两个，请先确认用于起卦的两个数及顺序。")
    return _select_pair(pairs, text[previous_end:]) if pairs else None


def explicit_pair(message, *, strict=False):
    """Return the ordered pair, distinguishing conflicts from absent input on writes."""
    text = " ".join(unicodedata.normalize("NFKC", message).split())
    try:
        return _resolve_numbers(text)
    except AmbiguousPair:
        if strict:
            raise
        return None


_HOUR_TERM = r"(?:(?:当前|当下|现在|起卦时?)的?)?时辰数?"
_HOUR_ACTION = r"(?:[加算]进(?:去|来)?|[加算计][入上]|参与|纳入|考虑|叠加|加)"
_HOUR = re.compile(
    rf"(?P<negative>{_NEGATIVE}再?)?"
    rf"(?:{_HOUR_ACTION}{_HOUR_TERM}"
    rf"|(?:把|将)?{_HOUR_TERM}(?:也|都)?"
    r"(?:记(?:下(?:来)?|录),?(?:但|而)?)?"
    rf"(?P<exclude>{_NEGATIVE}再?)?(?:要|请)?(?:一并|一起)?{_HOUR_ACTION}"
    rf"|(?P<record>{_HOUR_TERM}(?:只|仅)(?:作)?记录|(?:只|仅)记录{_HOUR_TERM}))"
)
_COMPARE_HOURS = re.compile(r"对比|比较|分别(?:算|起|用|看|按)|各算|各起|两种取法")
_HOUR_QUESTION = re.compile(
    rf"(?:要不要|是否|加不加|算不算)(?:把|将|加上?|计入|算入)?{_HOUR_TERM}"
    rf"|{_HOUR_TERM}(?:要不要|是否|加不加|算不算)"
)


def requested_hour(message, *, default=None):
    """Return a required flag, the caller's default, or None for an explicit comparison."""
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", message))
    compare = _COMPARE_HOURS.search(text)
    if _HOUR_QUESTION.search(text):
        if compare:
            return None
        raise AmbiguousPair("未明确时辰取法，请确认动爻是否加时辰。")
    if compare and re.search(r"(?:加[和与、/]不加|不加[和与、/]加)" + _HOUR_TERM, text):
        return None
    choices = set()
    for match in _HOUR.finditer(text):
        if re.search(_CORRECTION + r":?$", text[:match.start()]):
            choices.clear()
        choices.add(not (match["negative"] or match["exclude"] or match["record"]))
    if len(choices) == 2:
        if compare:
            return None
        raise AmbiguousPair("加时与不加时指令冲突，请确认动爻是否加时辰。")
    return next(iter(choices), default)


def with_pair_details(chart, actual):
    meta = chart.get("castMeta") or {}
    resolved = meta.get("resolvedNumbers") or {}
    if meta.get("method", actual.get("method")) != "number_pair" or not resolved:
        return chart
    snapshot = meta.get("inputSnapshot") or {}
    sources = [v for v in (snapshot.get("numbers"), actual.get("numbers"),
                           resolved.get("originalNumbers")) if v is not None]
    numbers = sources[0] if sources else None
    if (not isinstance(numbers, list) or len(numbers) != 2
            or any(type(n) is not int or not 1 <= n <= 10**12 for n in numbers)
            or any(v != numbers for v in sources)):
        return chart
    a, b = numbers
    pair_sum = a + b
    upper, lower = a % 8 or 8, b % 8 or 8
    hour = resolved.get("hour", 0)
    if type(hour) is not int or not 0 <= hour <= 12:
        return chart
    flags = (snapshot.get("includeHour"), actual.get("include_hour"))
    if any(flag is not None and flag is not bool(hour) for flag in flags):
        return chart
    total = pair_sum + hour
    moving = total % 6 or 6
    if (resolved.get("upper") != upper or resolved.get("lower") != lower
            or resolved.get("pairSum", pair_sum) != pair_sum or resolved.get("total") != total
            or resolved.get("moving") != moving or chart.get("movingLine", moving) != moving
            or (resolved.get("movingCalculation") or {}).get("dividend", total) != total):
        return chart

    def trigram(n):
        return f"{n} 除以 8 余 {n % 8}" + ("，取 8" if n % 8 == 0 else "")

    text = (f"原始报数为 {a}、{b}。上卦取数：{trigram(a)}。下卦取数：{trigram(b)}。"
            f"动爻取数：原始报数之和 {a} + {b} = {pair_sum}")
    if hour:
        branch = "子丑寅卯辰巳午未申酉戌亥"[hour - 1]
        if resolved.get("hourBranch", branch) != branch:
            return chart
        text += f"，加{branch}时数 {hour}，{pair_sum} + {hour} = {total}"
    else:
        text += "，不加时辰"
    text += f"。{total} 除以 6 余 {total % 6}" + ("，取 6" if total % 6 == 0 else "")
    text += f"，{'初二三四五上'[moving - 1]}爻动。"

    def calculation(n, base):
        return {"dividend": n, "divisor": base, "remainder": n % base,
                "zeroMeans": base, "resolvedNumber": n % base or base}

    details = {"totalMeaning": "两数与时辰数之和" if hour else "两数之和",
               **resolved, "originalNumbers": numbers.copy(), "pairSum": pair_sum,
               "upperCalculation": calculation(a, 8), "lowerCalculation": calculation(b, 8),
               "movingCalculation": {**(resolved.get("movingCalculation") or {}), **calculation(total, 6)},
               "calculationText": text}
    return {**chart, "castMeta": {**meta, "resolvedNumbers": details}}


def _compact_formula(value):
    # Normalize notation only. Never evaluate expressions from a model response.
    value = re.sub(r"[\s*`]", "", unicodedata.normalize("NFKC", value))
    value = (value.replace("除以", "÷").replace("余数为", "余").replace("余数", "余")
             .replace("等于", "=").replace("加上", "+").replace("加", "+"))
    value = re.sub(r"(?<=\d)(?:%|mod)([68])=", r"÷\1余", value, flags=re.I)
    return re.sub(r"(\d+)=([68])×(\d+)\+(\d+)(?:,余\4)?", r"\1÷\2=\3余\4", value)


def _correct_zero_labels(reply, resolved):
    # A remainder of six is valid for a trigram. Only correct it for line selection.
    if 8 in (resolved.get("upper"), resolved.get("lower")):
        reply = re.sub(r"余(?:数为|数)?\s*[8八](?=\s*(?:为|取|对应|配|是|属|→|即)\s*坤)",
                       "余 0，取 8", reply)
    if resolved.get("moving") == 6:
        reply = re.sub(r"余(?:数为|数)?\s*[6六](?=\s*[，,]?\s*(?:为|取|对应|是)?\s*(?:上|第?[六6])爻)",
                       "余 0，取 6", reply)
    return reply


def _matches_pair(reply, resolved):
    numbers = resolved.get("originalNumbers")
    if not isinstance(numbers, list) or len(numbers) != 2:
        return False
    a, b = numbers
    hour = resolved.get("hour", 0)
    if any(type(n) is not int for n in (a, b, hour)) or not 0 <= hour <= 12:
        return False
    total = a + b + hour
    moving = total % 6 or 6
    value = _compact_formula(reply)
    # An explanation of zero handling can follow the remainder in a separate clause.
    value = re.sub(r"余0[,;。]余0(?:时)?(?:同样)?(?:按规则)?(?:取|按|作)([68])(?:计|取)?", r"余0取\1", value)
    value = re.sub(r"余0。按余0取([68])的规则,取\1", r"余0取\1", value)
    value = value.replace("余0,仍取", "余0取")
    # Expand only the verified numerator, including a second written quotient.
    terms = f"{a}+{b}" + (f"+{hour}" if hour else "")
    numerator = re.escape(terms)
    branches = "子丑寅卯辰巳午未申酉戌亥"
    if hour:
        branch = branches[hour - 1]
        numerator = fr"{a}\+{b}\+(?:{branch}?时(?:辰)?数?)?{hour}"
    value = re.sub(fr"\({numerator}\)÷6(?:[=,]{total}÷6)?(?=余)",
                   f"{terms}={total},{total}÷6", value)
    # The three divisions may be reported in any order. A multiset keeps
    # duplicate operands when the two original numbers happen to be equal.
    divisions = re.finditer(r"(?<!\d)(\d+)÷(\d+)(?:(?:=|,?商(?:为)?)(\d+))?,?余(\d+)(?:,?取(\d+))?", value)
    expected = Counter(((str(a), '8'), (str(b), '8'), (str(total), '6')))
    seen_sides = set()
    for match in divisions:
        operand, divisor, quotient, remainder, taken = match.groups()
        key = (operand, divisor)
        if not expected[key]:
            return False
        expected[key] -= 1
        n, base = int(operand), int(divisor)
        if quotient is not None and quotient != str(n // base):
            return False
        if remainder != str(n % base) or ((taken or not n % base) and taken != str(n % base or base)):
            return False
        if base == 8:
            # Only bind names to their own division, not to the changed hexagram.
            prefix = re.search(r"([上下])卦(?:取数|取|为)?[:=]?$", value[max(0, match.start()-8):match.start()])
            tail = value[match.end():match.end() + 8]
            suffix = re.match(r"(?:,?(?:取|为))?(?:([上下])卦)?(?:为|取)?([乾兑离震巽坎艮坤])?", tail)
            if suffix[2] and suffix[2] != "乾兑离震巽坎艮坤"[(n - 1) % 8]:
                return False
            sides = {side for side in (prefix and prefix[1], suffix[1]) if side}
            if len(sides) > 1 or sides & seen_sides or any(n != (a if side == "上" else b) for side in sides):
                return False
            seen_sides.update(sides)
    if any(expected.values()):
        return False
    # Mentioning the cast time is allowed even if the hour was not added.
    labels = re.findall(fr"([{branches}])时(?:辰)?数?(\d*)", value)
    if hour and any(branch != branches[hour - 1] or num and num != str(hour)
                    for branch, num in labels):
        return False
    if not hour and re.search(fr"(?<!不)\+[{branches}]时", value):
        return False
    if hour and "不+时辰" in value:
        return False
    value = re.sub(fr"[{branches}]?时(?:辰)?数?(?=\d)", "", value)
    if hour:
        value = value.replace(f"{a+b},+{hour}得{total}", f"{a+b},{a+b}+{hour}={total}")
    sums = re.findall(r"(?<![\d+])\d+(?:\+\d+)+=\d+", value)
    pair = f"{a}+{b}={a + b}"
    options = [[pair]] if not hour else [[f"{a}+{b}+{hour}={total}"],
                                        [pair, f"{a + b}+{hour}={total}"]]
    line = "初二三四五上"[moving - 1]
    value = value.replace("第六爻(上爻)动", "上爻动").replace("第一爻(初爻)动", "初爻动")
    positions = re.findall(r"(?<!这)(?:第)?([初一二三四五六上1-6])爻动|动爻(?:为|是)?第?([初一二三四五六上1-6])爻", value)
    return any(sorted(sums) == sorted(option) for option in options) and bool(positions) and all(
        (left or right) in (line, "一二三四五六"[moving - 1], str(moving)) for left, right in positions)


def requested_pair(question, envelope):
    """Return the one verified pair whose calculation was requested."""
    rows = (envelope or {}).get("results") or []
    requests = ("算式", "公式", "计算过程", "取数过程", "怎么算")
    if len(rows) != 1 or not any(w in (question or "") for w in requests):
        return None
    if "只给结论" in question or any(
        negative in clause
        for clause in question.replace("，", "。").replace("；", "。").split("。")
        if any(w in clause for w in requests)
        for negative in ("不用", "不要", "无需", "省略", "不必")
    ):
        return None
    chart = rows[0].get("chart") or {}
    meta = chart.get("castMeta") or {}
    resolved = meta.get("resolvedNumbers") or {}
    if meta.get("method") == "number_pair":
        extra = (rows[0].get("additional_analysis") or {}).get("analysis") or {}
        details = extra.get("numberPairDetails") or {}
        if details.get("calculationText"):
            return {**resolved, **details, "movingCalculation": {
                **(resolved.get("movingCalculation") or {}), **(details.get("movingCalculation") or {})}}
        if resolved.get("calculationText"):
            return resolved
    return None


def _replace_pair_block(reply, text):
    """Replace a complete calculation as a unit before considering individual clauses."""
    # A model may explain zero handling between steps or use 加…得 instead
    # of +…=. Replacing just the divisions would orphan those explanations.
    lines = reply.splitlines(keepends=True)
    block = []
    labels = set()
    replaced = False
    for i, line in enumerate(lines):
        compact = _compact_formula(line)
        fields = re.findall(r"(上卦|下卦|动爻)(?:取数|算式)?[:=]", compact)
        arithmetic = re.search(r"\d÷[68]|\d\+\d|原始报数", compact)
        standalone = re.match(r"^(?:[-•]|\d+[.、])?(?:原始报数|上卦|下卦|动爻)", compact)
        if (standalone and arithmetic and
                not re.search(r"本卦|互卦|变卦|体卦|用卦|面试|项目|[《「]|\d+[年月日点]|\d+:\d+", compact)):
            block.append(i)
            labels.update(fields)
            if len(labels) == 3:
                first = block[0]
                if first and re.fullmatch(r"(?:写成|换成)?带商的算式(?:,依次是|如下)?:",
                                          _compact_formula(lines[first - 1])):
                    first -= 1
                for j in range(first, i + 1):
                    lines[j] = ""
                if not replaced:
                    lines[first] = text + ("\n" if line.endswith("\n") else "")
                replaced = True
                labels.clear()
                block.clear()
        elif compact:
            labels.clear()
            block.clear()
    if replaced:
        return re.sub(r"\n{3,}", "\n\n", "".join(lines)).strip()
    return None


def ensure_requested_calculation(reply, question, envelope):
    """单盘明确要求算式时，补齐模型漏写的标准计算过程。"""
    resolved = requested_pair(question, envelope)
    if not resolved:
        return reply
    result = _deduplicate_pair(reply, resolved)
    text = resolved["calculationText"]
    if text in result and re.search(r"商(?:和|与|及|、)余数", question):
        # A fallback to the chart text must still include requested quotients.
        expanded = re.sub(r"(\d{1,13}) 除以 ([68]) 余", lambda m:
                          f"{m[1]} 除以 {m[2]}，商 {int(m[1]) // int(m[2])}，余", text)
        result = result.replace(text, expanded)
    return result


def _deduplicate_pair(reply, resolved):
    text = resolved["calculationText"]
    reply = _correct_zero_labels(reply, resolved)
    # Collapse old appended templates before checking the model's own work.
    if text in reply:
        # Remove the wrapper only when it belongs to this exact template.
        # Do not strip other quoted explanations or unrelated empty markers.
        literal = re.escape(text)
        quoted = "|".join(re.escape(a) + r"\s*" + literal + r"\s*" + re.escape(b)
                          for a, b in (("「", "」"), ("“", "”"), ("『", "』"), ('"', '"'), ("`", "`")))
        template = re.compile(
            r"(?:^[ \t]*(?:[-*]|\d+[.、])[ \t]+)?"
            r"(?:(?:\*\*)?(?:盘面记录的|盘面上的|工具返回的)?"
            r"(?:原式|原始算式|计算公式|计算过程|起卦算式|取数原文|算式原文|这盘的取数)"
            r"(?:原文)?(?:为|是|如下)?(?:\*\*)?[ \t]*[:：](?:\*\*)?\s*)?"
            rf"(?:{quoted}|{literal})(?:[。.]?[ \t]*(?=\n|$))?", re.M)
        rest = re.sub(r"\n{3,}", "\n\n", template.sub("", reply)).strip()
        other = _compact_formula(rest)
        if not re.search(r"\d÷\d", other):
            numbers = resolved.get("originalNumbers") or []
            if len(numbers) == 2:
                a, b = numbers
                # Remove only a standalone repetition of the verified sum.
                extra = re.compile(rf"(?m)^[ \t]*(?:原始报数之和|两数之和|动爻取数)?[：: \t]*"
                                   rf"{a}[ \t]*\+[ \t]*{b}[ \t]*=[ \t]*{a+b}[。 \t]*$")
                reply = extra.sub("", reply).strip()
                rest = extra.sub("", rest).strip()
            return reply if reply.count(text) == 1 else rest + ("\n\n" if rest else "") + text
        reply = rest
    if _matches_pair(reply, resolved):
        return reply
    block = _replace_pair_block(reply, text)
    if block is not None:
        return block

    # Replace only recognizable calculation clauses. Keep free-form analysis
    # and any unrelated dates or quantities, even within the same paragraph.
    parts = re.split(r"(?<=[，,；;。\n])", reply)
    formula = re.compile(r"[0-9÷+=余商即取上下卦动爻算式原始报数为之和时辰不子丑寅卯午未申酉戌亥"
                         r"乾兑离震巽坎艮坤初一二三四五六第故,。;:、()]+")
    has_division = "÷" in _compact_formula(reply)
    replace = []
    for index, part in enumerate(parts):
        compact = _compact_formula(re.sub(r"^\s*(?:[-*]|\d+[.、])\s*(?=上卦|下卦|动爻)", "", part))
        if not formula.fullmatch(compact):
            continue
        if re.search(r"[\d)]÷\d|动爻算式|原始报数|不\+时辰|时数\d", compact):
            replace.append(index)
        elif re.search(r"\d\+\d.*=", compact) and (has_division or "动爻" in part):
            replace.append(index)
        elif (replace and index == replace[-1] + 1
              and re.fullmatch(r"(?:余\d+)?(?:故|第|取|为|即)*(?:[初一二三四五六上1-8](?:爻动)?|[乾兑离震巽坎艮坤])[。;,]?", compact)):
            replace.append(index)
    if replace:
        for index in range(replace[0], replace[-1] + 1):
            if not parts[index].strip():
                parts[index] = ""
        for index in replace:
            parts[index] = ""
        parts[replace[0]] = text
        return "".join(parts)
    return reply.rstrip() + "\n\n" + text
