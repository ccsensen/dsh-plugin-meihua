"""Keep the conclusion of a Meihua reading within the current cast's evidence."""
from __future__ import annotations

from .assets import load_json, reading_copy

import re

from .horary_timing.meihua import _whole_numbers, timing_restriction
from . import meihua_analysis

_COPY = reading_copy("reply")

# Use the host's exported entry and overview marker grammar without importing the host.
_ENTRY_ID = r"(?:e:[0-9a-f]{14}(?::s[1-9][0-9]?)?|p:[0-9a-f]{14})"
_OVERVIEW_ID = (
    r"(?:o:(?:bazi|ziwei|liuyao|liuren|qimen|taiyi|meihua|xiangshu|qizheng|zeri|yunqi):|x:)"
    r"(?:总论|官禄事业|财运|灾祸官非|疾病健康|婚姻|性情|寿夭|子女|出行|天时地理|求谋|学业|父母|兄弟)"
)
_ANSWER_MARKER = re.compile(
    r"(?<!\x60)(?:" + "|".join(
        re.escape(left) + (r"(?:" + _ENTRY_ID + "|" + _OVERVIEW_ID + ")" if left != "‹" else _ENTRY_ID)
        + re.escape(right) for left, right in ("[]", "［］", "【】", "（）", "‹›")
    ) + r")(?!\()"
)

# What the subject can do, the basis for cooperation, and what remains unverified.
_SCENES = {key: tuple(items) for key, items in load_json("rules/reply-scenes.json").items()}

_CAREER_EFFORT = _COPY["career_effort"]
_EXIT_GOAL = re.compile(r"解约|退伙|散伙|交接收尾|收尾交接|退出交接|(?:结束|停止).{0,12}?(?:合作|合伙)")
_EXIT_ACTION = re.compile(r"退出|撤出|解除|终止")
_PARTNERSHIP = re.compile(r"合作|合伙|合同|协议|合约")
_ASK_SIGN = re.compile(r"(?:能否|能不能|是否|想|如何)(?:顺利|重新|继续)?(?:续签|签约|签(?:订|署)?(?:合作)?(?:协议|合同))")


def _career_scene(matter):
    if re.search("面试|招聘|求职|录用|应聘", matter):
        return "面试"
    # 先看最后明确提出的问题。
    goals = re.sub(r"(?:退出|解约|终止|解除)(?:条款|机制|约定)", "", matter)
    for clause in reversed(re.split(r"[，,。！？；;\n]", goals)):
        if re.search(r"不想|不打算|不考虑|不是问|不问|并非|无意|无需", clause):
            continue
        if _ASK_SIGN.search(clause):
            return "合作"
        if _EXIT_GOAL.search(clause) or (_PARTNERSHIP.search(clause) and _EXIT_ACTION.search(clause)):
            return "退出合作"
        if _PARTNERSHIP.search(matter) and re.search(r"(?:能否|能不能|如何|怎么)(?:顺利|提前|平稳)?退出", clause):
            return "退出合作"
    return "合作" if _PARTNERSHIP.search(matter) or re.search("签约|续签|谈判", matter) else "事业"


def scene_conclusion(envelope):
    """Use only the main relationship of a single cast. Never promote a later stage."""
    results = (envelope or {}).get("results") or []
    if len(results) != 1:
        return None
    raw = meihua_analysis.for_reply(results[0])
    chart = raw.get("chart") or {}
    analysis = chart.get("sceneAnalysis") or raw.get("sceneAnalysis") or {}
    current = [r for r in analysis.get("rows") or [] if r.get("stage") == "use"]
    if len(current) != 1:
        return None
    row = current[0]
    relation = row.get("relation")
    source = (chart.get("bodyUseRelation") or {}).get("relation")
    if source and source != relation:
        return None
    if relation == "用克体":
        return _COPY["external_pressure"]
    if relation not in ("体生用", "体克用", "比和"):
        return None

    scene = analysis.get("scene")
    matter = chart.get("question") or (raw.get("input") or {}).get("question") or ""
    if scene == "求财" and re.search("款|催收|到账|收回|欠账|还钱", matter):
        scene = "回款"
    if scene == "事业":
        scene = _career_scene(matter)
    agency, basis, limit = _SCENES.get(scene, (
        _COPY["default_scene"], _COPY["default_scene_2"], _COPY["default_scene_3"]))
    if relation == "体生用":
        effort = _CAREER_EFFORT.get(scene)
        if not effort:
            return None
        capacity = _COPY["limited_capacity"] if analysis.get("bodySeason") in ("休", "囚", "死") else ""
        return _COPY["expense"].format(capacity, effort, limit)
    if relation == "体克用":
        qualification = {
            "体弱用强": _COPY["weak_body"],
            "体用俱弱": _COPY["both_weak"],
            "体用俱强": _COPY["both_strong"],
        }.get((row.get("control") or {}).get("balance"), "")
        if not qualification and analysis.get("bodySeason") in ("休", "囚", "死"):
            qualification = _COPY["weak_control"]
        separator = "。" if scene == "退出合作" else "，"
        return _COPY["control"].format(qualification, agency, separator, limit)

    harmony = row.get("harmony") or {}
    if scene == "回款":
        limit = _COPY["repayment"]
    balance = {"双方偏弱": _COPY["shared_capacity"], "强弱不一": _COPY["shared_capacity_2"]}.get(harmony.get("balance"), "")
    lead = _COPY["harmony"].format(basis, balance, limit)
    risks = []
    for phase, label in (("过程", "过程中"), ("后续", "后期")):
        constraints = [r for r in harmony.get("constraints") or []
                       if r.get("phase") == phase and r.get("label") in ("体互", "用互", "变用卦")]
        if constraints:
            names = "、".join(c["label"] for c in constraints)
            risks.append(_COPY["phase_pressure"].format(label, names))
    return lead + ("。".join(risks) + "。" if risks else "")


def followup_chart(history, question):
    """Only an explicit continuation of the last completed Meihua reading can reuse it."""
    if (not re.search(r"原卦|原盘|这卦|这个卦|这张盘|这笔|刚才|上面|刚刚|所以|到底|那就|确定吗|一定能|肯定能|那.*(?:哪天|多久|几号|放榜|公布|婚期)|按卦数", question or "")
            or re.search(r"另问|换个|重新起|另起|六爻|塔罗|八字|紫微|奇门|六壬", question)):
        return None
    last = next((m for m in reversed(history) if m.get("role") == "assistant"), None)
    if not last or last.get("status") not in (None, "completed"):
        return None
    charts = last.get("charts") or {}
    if any(charts.get(key) for key in ("liuyao", "tarot", "qimen", "liuren", "taiyi", "qizheng")):
        return None
    return charts.get("meihua")


def followup_conclusion(history, question):
    return scene_conclusion(followup_chart(history, question))


def timing_boundary(question, envelope=None):
    """Only the current question or one identified chart can constrain delivery."""
    results = (envelope or {}).get("results") or []
    raw = results[0] if len(results) == 1 else {}
    original = (raw.get("input") or {}).get("question") or (raw.get("chart") or {}).get("question")
    return (timing_restriction(question) or raw.get("timing_restriction")
            or (raw.get("additional_analysis") or {}).get("analysis", {}).get("timingRestriction")
            or timing_restriction(original))


_SURNAME_COUNT = re.compile(r"姓[^。？！\n]{0,18}(?:笔[画划]|[\d一二两三四五六七八九十百千]\s*[画划])")


def asks_chart_terms(question):
    return bool(re.search(r"间接|生克|作用阶段|全卦数|九宫数|按卦数", question or "")
                or _SURNAME_COUNT.search(question or ""))


def _explain_strokes(text, raw, question):
    """Mention an explicitly supplied stroke count only on the turn that asks for it."""
    actual = raw.get("input") or {}
    if (actual.get("method") != "time" or not _SURNAME_COUNT.search(question or "")
            or re.search(r"(?:不必|不用|不要|无需|别)[^，。；\n]{0,8}(?:笔画|加数)", question)):
        return text
    extra = (raw.get("additional_analysis") or {}).get("analysis") or {}
    detail = extra.get("additionDetail") or actual.get("addition_detail") or {}
    value = detail.get("value")
    resolved = (raw["chart"].get("castMeta") or {}).get("resolvedNumbers") or {}
    if (detail.get("strategy") != "surname_strokes" or detail.get("source") != "user_provided"
            or actual.get("addition_strategy", "surname_strokes") != "surname_strokes"
            or actual.get("addition_detail", detail) != detail
            or type(value) is not int or not 1 <= value <= 1000
            or any(actual.get(key, value) != value for key in ("addition_value", "surname_strokes"))
            or resolved.get("sequenceAddend", value) != value):
        return text
    if re.search(r"(?:姓|字|你报|你给|你提供)[^。\n]{0,18}[画划][^。\n]{0,12}(?:加|取|入卦)"
                 r"|(?:加数|计入|加上|加了|取用)[^。\n]{0,20}[画划]", text):
        return text
    note = f"起卦时取你提供的姓氏总笔画（{value} 画）作为加数。"
    # Leave the answer's lead intact and place the source beside the calculation.
    pos = re.search(r"(?m)^(?!(?:#|[-*]|\d+\.))(?=[^\n。]{0,28}(?:起卦|卦象|动爻|起得))", text)
    if pos:
        return text[:pos.start()] + note + text[pos.start():]
    return text.rstrip() + "\n\n" + note


def _comparison_duration(chart):
    """Match only this chart's distinct secondary sum, in digits or Chinese."""
    try:
        first, second = (v["合计"] for v in _whole_numbers(chart)["variants"])
    except (KeyError, TypeError, ValueError):
        return None
    if first == second:
        return None
    tens, ones = divmod(second, 10)
    digits = "零一二三四五六七八九"
    han = (digits[tens] if tens > 1 else "") + ("十" if tens else "") + (digits[ones] if ones else "")
    return re.compile(rf"(?<![\d零一二两三四五六七八九十百])({second}|{han})\s*个?[年月日天](?!前|后|内|级)")


_TRIGRAM = r"[乾兑离震巽坎艮坤][金木水火土]"
_SEASON_FACT = re.compile(
    rf"(?P<name>{_TRIGRAM})(?:在(?P<month>[子丑寅卯辰巳午未申酉戌亥])月)?"
    r"(?:也|亦)?(?:处于|处|为|属|是)?(?P<state>当令(?:为[旺相休囚死])?|当旺|[旺相休囚死])(?:地)?(?=[，,。、；：！\n]|$)")
_MUTUAL_FACT = re.compile(
    rf"(?P<left>体互|用互|体卦?|用卦?)(?P<a>{_TRIGRAM})?(?P<action>[生克])"
    rf"(?P<right>体互|用互|体卦?|用卦?)(?P<b>{_TRIGRAM})?(?!互|卦|神|[乾兑离震巽坎艮坤])"
    r"(?P<balance>(?:说明|表示)[^，。\n]{1,40}，但它以[旺相休囚死]克你的[旺相休囚死])?")


def _checked_scene_facts(text, chart, question="", *, raw=None):
    """Verify explicit current-chart facts even when the question did not name a term."""
    from .elements import TRIGRAM_ELEMENTS, element_relation

    rows = (chart.get("sceneAnalysis") or {}).get("rows") or []
    states = chart.get("seasonalState") or {}
    names, seasons = {}, {}
    for label, key in (("体", "body"), ("用", "use"), ("体互", "bodyMutual"),
                       ("用互", "useMutual"), ("变用", "changedUse")):
        node = chart.get(key + "Trigram") or {}
        name, element = node.get("name"), node.get("element")
        if not name or not element or TRIGRAM_ELEMENTS.get(name) != element:
            continue
        names[label] = name + element
        state = states.get("changed" if key == "changedUse" else key)
        seasons.setdefault(name + element, set()).add(state)

    def season(m):
        matches = seasons.get(m["name"], set())
        # A later clause can negate advice without negating the preceding fact.
        prefix = m.string[:m.start()]
        if len(matches) != 1 or "不是" in prefix.rsplit("；", 1)[-1]:
            return m[0]
        months = re.findall(r"([子丑寅卯辰巳午未申酉戌亥])月", prefix)
        month = m["month"] or (months[-1] if months else None)
        if month and month != states.get("monthBranch"):
            return m[0]
        state, = matches
        stated = "旺" if m["state"] in ("当令", "当旺", "当令为旺") else m["state"]
        if state not in ("旺", "相", "休", "囚", "死") or state == stated:
            return m[0]
        when = f"在{m['month']}月" if m["month"] else ""
        return f"{m['name']}{when}为{state}"

    def direction(m):
        left, right = m["left"].removesuffix("卦"), m["right"].removesuffix("卦")
        if not all(key in names for key in (left, right, "体")):
            return m[0]
        if (m["a"] and m["a"] != names[left]) or (m["b"] and m["b"] != names[right]):
            return m[0]
        # Two mutual trigrams can act on each other independently of the body.
        if (left in ("体互", "用互")) == (right in ("体互", "用互")):
            return m[0]
        if element_relation(names[left][-1], names[right][-1]) == "体" + m["action"] + "用":
            return m[0]
        mutual = left if left in ("体互", "用互") else right
        stage = "body_mutual" if mutual == "体互" else "use_mutual"
        relations = [row.get("relation") for row in rows if row.get("stage") == stage]
        relation = element_relation(names["体"][-1], names[mutual][-1])
        if relations != [relation]:
            return m[0]
        body, other = "体卦" + names["体"], mutual + names[mutual]
        if relation == "比和":
            fact = body + "与" + other + "比和"
        elif relation.startswith("体"):
            fact = body + relation[1] + other
        else:
            fact = other + relation[1] + body
        if m["balance"] and states.get("body") in ("休", "囚", "死"):
            fact += "，但体卦处" + states["body"]
        return fact

    def check(sentence):
        if re.search(r'原文|原话|误写|错误|反例|不应|不能说|并非|不代表|不等于|未必|假如|如果|举例|「|“|《|"|[？?]', sentence):
            return sentence
        checked = _SEASON_FACT.sub(season, sentence)
        return checked if "不是" in sentence else _MUTUAL_FACT.sub(direction, checked)

    # A control relationship in the mutual or changed hexagram alone is not MH6.
    current = [row for row in rows if row.get("stage") == "use"]
    if (len(current) == 1 and current[0].get("relation") == "体克用"
            and (chart.get("bodyUseRelation") or {}).get("relation") == "体克用"
            and current[0].get("control") and {"体", "用"} <= names.keys()
            and element_relation(names["体"][-1], names["用"][-1]) == "体克用"):
        text = _checked_control(text, chart, question, names, raw or {})
    return "".join(check(s) for s in _sentences(text))


_PHASE_NAMES = {"mutual": "互卦阶段", "changed": "变卦阶段"}
_PATH_STAGE = re.compile(
    r"(?P<stage>(?:当下|当前|起始)(?:这?一?层)?（本卦阶段）|(?:本卦|互卦|变卦|过程|后续)阶段)"
    r"(?P<lead>[，,]?[^。，,；\n]{0,22}?)(?P<link>(?:体互|用互|变用卦?|用卦?)?"
    rf"{_TRIGRAM}[生克](?:体互|用互|变用卦?|用卦?)?{_TRIGRAM})")
_UNSUPPORTED_LIST = re.compile(
    r"(?m)^(?P<heading>(?:#{1,6} *|[一二三四五六七八九十\d]+[、.．] *)?[^\n。：:]{0,18}间接[^\n。：:]{0,12})"
    r"(?:[：:][^\n]*)?\n+(?P<intro>[^\n]{0,160}条间接[^\n]{0,36})\n+"
    r"(?P<items>(?:^第[一二三四五六七八九十\d]+条[，、： ]+[^\n]+(?:\n+|$))+)")


def _rebuild_indirect_list(section, facts, nodes, body):
    """Keep direct facts and advice when the list uses only the body or month as sources."""
    if re.search(r"原文|反例|错误|举例|不是|并非", section["intro"]):
        return None
    claims = [re.sub(r"^第.{1,3}条[，、： ]+", "", s)
              for s in section["items"].splitlines() if s.strip()]
    if not all(re.match(r"(?:[子丑寅卯辰巳午未申酉戌亥]月|月令|体卦?[木火土金水])", s) for s in claims):
        return None
    paragraphs = [section["heading"], *facts]
    for node in nodes.values():
        direct = node.get("direct")
        if direct not in ("体生用", "体克用"):
            continue
        target = (node.get("label") or "").removesuffix("卦")
        name = (node.get("name") or "") + (node.get("element") or "")
        for claim in claims:
            if "间接" not in claim and claim.startswith(f"体{body[-1]}{direct[1]}{target}{name}"):
                claim = re.sub(r"[一二两三四五六七八九十\d]+条合起来", "综合来看", claim)
                paragraphs.append("再看直接作用。" + claim)
    return "\n\n".join(paragraphs)


def _checked_paths(text, chart):
    """Use the recorded order of the two roles, never the phase of the via node alone."""
    analysis = chart.get("indirectAnalysis") or {}
    nodes = {n.get("stage"): n for n in analysis.get("nodes") or []}
    body = chart.get("bodyTrigram") or {}
    body_name = (body.get("name") or "") + (body.get("element") or "")
    if not re.fullmatch(_TRIGRAM, body_name):
        return text
    facts, omitted = [], []
    for path in analysis.get("paths") or []:
        left, right = (nodes.get(path.get(key)) or {} for key in ("from", "via"))
        phase = _PHASE_NAMES.get(path.get("phase"))
        a, b = ((n.get("name") or "") + (n.get("element") or "") for n in (left, right))
        if (not phase or not all(re.fullmatch(_TRIGRAM, name) for name in (a, b))
                or not all(n.get("label") and n.get("season") for n in (left, right))
                or not all(path.get(k) for k in ("toB", "toBody", "type", "strength", "meaning"))):
            return text  # An incomplete historical record cannot support a replacement.
        link = f"{left['label']}{a}{path['toB']}{right['label']}{b}"
        fact = (f"{phase}，{link}，{b}再{path['toBody']}体卦{body_name}，属于{path['type']}。"
                f"{a}为{left['season']}、{b}为{right['season']}，这一路{path['strength']}，{path['meaning']}。")
        facts.append((link, phase))
        # Err on the side of leaving a paraphrase alone. A reverse explanation
        # can name the via trigram before the source, or mention only the elements.
        lterm = rf"(?:{a}|{re.escape(left['label'].removesuffix('卦'))})"
        rterm = rf"(?:{b}|{re.escape(right['label'].removesuffix('卦'))})"
        if (path["type"] not in text and a[-1] + path["toB"] + b[-1] not in text
                and not re.search(rf"{lterm}[^。\n]{{0,24}}{rterm}|{rterm}[^。\n]{{0,24}}{lterm}", text)):
            omitted.append(fact)
    if not facts:
        return text

    def phase_label(m):
        # An unlabelled pair can occur at more than one stage in the same cast.
        phases = {stage for link, stage in facts if link.endswith(m["link"])}
        if len(phases) != 1:
            return m[0]
        expected = next(iter(phases))
        if m[0].startswith((expected, "过程阶段" if expected == "互卦阶段" else "后续阶段")):
            return m[0]
        return expected + m["lead"] + m["link"]

    text = "".join(s if re.search(r"原文|原话|错误|不应|不是|并非|举例|「|“|《|[？?]", s)
                   else _PATH_STAGE.sub(phase_label, s) for s in _sentences(text))
    if not omitted:
        return text
    # The month sets strength. The body is the endpoint. Neither is a source
    # node. Replace only a list whose entries all use those unsupported sources.
    section = _UNSUPPORTED_LIST.search(text) if len(omitted) == len(facts) else None
    if section and (replacement := _rebuild_indirect_list(section, omitted, nodes, body_name)):
        return text[:section.start()] + replacement + "\n\n" + text[section.end():]
    if re.search(r"体卦|体互|用互|直接(?:作用|生克|关系)", text) and not re.search(r"原文|举例|反例|无法核实", text):
        return text.rstrip() + "\n\n再看间接作用。\n\n" + "\n\n".join(omitted)
    return text


_SCALE_ORDER = re.compile(re.escape(load_json("annotations/timing.json")["scale_order"]))
_SCALE = (r"(?:到|再)?(?:较|更|最|稍)?[远近](?:事|的|时)?(?:才|可|则)?"
          r"(?:按|看|参照?|用|以)[年月日天](?:为单位|看|计|算)?(?=[，,、；。！\n]|$)")
_SCALES = re.compile(rf"{_SCALE}(?:[，,、；]\s*{_SCALE})*")


def _checked_scale(sentence, basis):
    conditions = basis.get("conditions") or ""
    order = _SCALE_ORDER.search(conditions)
    if not order or re.search(r"不[能应宜]|并非|不是|[“”]", sentence):
        return sentence

    def verify(m):
        if re.search(r"远[^，,、；]{0,5}[月日天]|近[^，,、；]{0,5}年|(?:更|最)近[^，,、；]{0,5}月", m[0]):
            return order[0]
        return m[0]

    return _SCALES.sub(verify, sentence)


def checked_chart_terms(text, envelope, question):
    """Correct explicit labels only when a single identified chart supports them."""
    records = (envelope or {}).get("results") or []
    if len(records) != 1 or not text or not text.strip():
        return text
    raw = meihua_analysis.for_reply(records[0])
    chart = raw["chart"]
    if chart.get("sceneAnalysis"):
        text = _checked_scene_facts(text, chart, question, raw=raw)
    if not asks_chart_terms(question):
        return text
    text = _explain_strokes(text, raw, question)
    if "间接" in question and not re.search(r"(?:不必|不用|不要|无需|别)[^，。；\n]{0,6}间接", question):
        text = _checked_paths(text, chart)
    extra = (raw.get("additional_analysis") or {}).get("analysis") or {}
    basis = extra.get("wholeNumberBasis") or chart.get("wholeNumberBasis") or {}
    analysis = chart.get("indirectAnalysis") or {}
    nodes = analysis.get("nodes") or []
    labels = {n.get("label") for n in nodes if n.get("phase") == "mutual"}
    seasons = {n.get("name", "") + n.get("element", ""): n.get("season") for n in nodes
               if n.get("name") and n.get("element")}
    elements = {n.get("stage"): n.get("element") for n in nodes}
    body = (chart.get("bodyTrigram") or {}).get("element")
    weakened = {(elements.get(p.get("via")), body) for p in analysis.get("paths") or []
                if p.get("type") == "生助减弱" and p.get("toBody") == "生"}
    # If the description of a computed path claims its support disappears,
    # render that mechanism from the actual nodes, retaining surrounding advice.
    mechanisms = []
    for path in analysis.get("paths") or []:
        if path.get("type") != "生助减弱" or path.get("toBody") != "生":
            continue
        source, via = elements.get(path.get("from")), elements.get(path.get("via"))
        if all(x in {"金", "木", "水", "火", "土"} for x in (source, via, body)):
            mechanisms.append((re.compile(rf"({source}克(?:用卦?|体互|用互|变用卦?)?[乾兑离震巽坎艮坤]?{via})"
                                          rf"[，,][^。；，,\n不未非无]{{0,36}}(?:用生体|{via}生{body}|生助|相生|支持)"
                                          r"[^。；，,\n不未非无]{0,26}(?:打掉|消失|归零|失效|耗尽|断绝|中断|斩断|截断)"
                                          r"(?:，(?:属于|是)[“”]?生助减弱[”]?)?(?=[，。；\n]|$)"),
                               _COPY["weaker_path"].format(via, body)))
    mixed = any(t.get("mixed") and "生助减弱" in (t.get("effects") or [])
                for t in analysis.get("trends") or [])
    whole = "全卦数" in text or "九宫数" in text
    comparison = _comparison_duration(chart) if whole and "九宫" in text else None

    def support(m):
        # A weakening path affects the strength of assistance, not the generating relation.
        return "可能削弱" if (m[1], m[2]) in weakened else m[0]

    def strength(m):
        # 旺 and 相 are both strong but are distinct seasonal states.
        if (seasons.get(m[2]) == m[3] and seasons.get(m[4]) == m[5]
                and {m[3], m[5]} == {"旺", "相"}):
            return m["states"] + "双方均有力"
        return m[0]

    def check(sentence):
        if re.search(r"原文|原话|误写|错误|反例|不应|不能|并非|不是(?=[^，。；]{0,12}(?:三数|三个数|本卦|相生链|对照))|举例|「|《|[？?]", sentence):
            return sentence
        if basis and (whole or "全卦数" in question):
            sentence = _checked_scale(sentence, basis)
        for label in ("体互", "用互"):
            if label in labels:
                sentence = re.sub(rf"本卦(?=层?面?[的“\s]*体[克生]{label})", "互卦", sentence)
        if weakened:
            for pattern, explanation in mechanisms:
                sentence = pattern.sub(lambda m: m[1] + "，" + explanation, sentence)
            sentence = re.sub(r"(?<![不未无])(?:彻底|完全)?(?:截断|切断|阻断|斩断|断掉|拆掉)"
                              r"(?=[了“\s]*([木火土金水])生([木火土金水]))", support, sentence)
        if seasons:
            sentence = re.sub(r"(?P<states>([乾兑离震巽坎艮坤][金木水火土])([旺相])[、，,]\s*"
                              r"([乾兑离震巽坎艮坤][金木水火土])([旺相])[，,]\s*)"
                              r"(?:两[个方者头段边卦位处端路]{1,3}|双方|二者)(?:都|均)(?:很)?旺(?!相)", strength, sentence)
        if mixed:
            sentence = re.sub(r"拆掉(?=“[^”]{1,24}”的相生链)", "削弱", sentence)
            sentence = re.sub(r"([水火土金木]来?克[水火土金木]，)这条就断(?=[了。；，]|$)",
                              _COPY["weakened_support"], sentence)
        if whole and chart.get("mainHexagram") and chart.get("nuclearHexagram") and chart.get("changedHexagram"):
            sentence = re.sub(r"(?:报的)?三(?:个)?数(?:相加|合计|合)为全卦数",
                              "本、互、变卦六个经卦合计所得的全卦数", sentence)
        if comparison and "对照" in sentence:
            def unitless(m):
                left, right = sentence[:m.start()], sentence[m.end():]
                if (re.search(r"九宫数?[^。；]{0,12}对照[，,则为是合计\s]*$", left)
                        or re.match(r"\s*只(?:作|是|供)[^，。；]{0,12}对照", right)):
                    return m[1]
                return m[0]
            sentence = comparison.sub(unitless, sentence)
        return sentence
    return "".join(check(s) for s in re.split(r"(?<=[。！？\n])", text))


_TIME_VALUE = re.compile(
    r"\d{1,4}[-./]\d{1,2}(?:[-./]\d{1,2})?(?!\d)|"
    r"[零〇一二两三四五六七八九十百半\d]+(?:个)?(?:年|月|周|星期|天|工作日|日|号|小时|时辰)(?!卦)|"
    r"(?:正|冬|腊)月(?:初|十|廿)?[一二三四五六七八九十]|"
    r"(?:本|这|今|明|后|下|下下)(?:周|星期|个月|月|年|天|日)|"
    r"(?:周|星期)[一二三四五六日天]|[上中下]旬|月底|月末|月初|年底|年初|"
    r"[子丑寅卯辰巳午未申酉戌亥](?:日|月|时)(?=前后|左右|公布|放榜|应验|结婚)"
)
_NOTICE = re.compile(r"通知|公告|官网|官方(?:已|定)|已公布|原定|你(?:提供|提到|说)|起卦(?:日|时间|时刻)")
_INFERENCE = re.compile(r"预计|推算|可能在|前后|左右|最早|最迟|最晚|落在|起算|倒推|卦数|应期|观察点")
_RESTRICTIONS = {
    "official_release": _COPY["official"],
    "marriage": _COPY["marriage"],
}


def checked_timing(text, boundary, question):
    """Filter a complete answer before emitting text, including lists and closing summaries."""
    if boundary not in _RESTRICTIONS or not text:
        return text
    source = re.sub(r"\s+", "", question or "")
    def safe(sentence):
        compact = re.sub(r"[\s*_~\x60]", "", sentence)
        values = _TIME_VALUE.findall(compact)
        if not values:
            return not re.search(r"按[年月日天]算的落点|卦数推算的日期|这几个日期|上述日期|"
                                 r"这[几一二两三四]个数分别对应|取快不取慢|取慢不取快|"
                                 r"只(?:是|借用).{0,12}卦数(?:推日子|定应期)", compact)
        # An official notice or cast time quoted by the user can be repeated as a fact.
        return (_NOTICE.search(compact) and not _INFERENCE.search(compact)
                and all(value in source for value in values))
    parts = re.split(r"(?<=[。！？\n])", text)
    kept = "".join(s for s in parts if safe(s)).strip()
    if kept == text.strip():
        return text
    # A filtered time section should not leave a dangling heading or a blank list item.
    kept = re.sub(r"(?m)^[ \t]*(?:[-*+]|\d+[.)、])[ \t]*$", "", kept).rstrip()
    kept = re.sub(r"(?:^|\n)(?:#{1,6}\s*|[一二三四五六七八九十]+、)[^。\n]{1,28}\Z", "", kept).rstrip()
    notice = _RESTRICTIONS[boundary]
    if not kept:
        return notice
    kept = re.sub(r"\n{3,}", "\n\n", kept)
    if boundary == "official_release" and re.search(r"以官方(?:通知|公告|公布)[^。]{0,8}为准", kept):
        return kept
    return kept if notice in kept else notice + "\n\n" + kept


# Match predictions separately from capabilities and chart facts.
_OUTCOME = (
    r"(?:催|拿|收|讨|追)回|要回(?=来|钱|款|欠款|尾款|这笔|全部|[，。！]|$)|回款|收齐|收到账款|到账|收款|结清|谈成|谈下|达成|签成|签约|签下|签单|合作成功|"
    r"缓和|和好|复合|改善|修复|见效|(?:见到|看到|取得|产生|有)(?:明显|实际)?(?:效果|成效)|过关|通过|录用|被录用|拿到offer|考上|考过|"
    r"落实|落地|实施|成功|成事|找到|找回|顺利|准点|失败|落选|被拒|成(?!为|本|绩|员|长|熟|果)"
)
_CLAIM = re.compile(
    rf"(?:肯定|一定|必然|必定|必|保证|确定|注定|稳|准|绝对|铁定)(?:能够|能|会|可以|要|就|不|顺利|马上|如期|全额|全部){{0,3}}(?:{_OUTCOME}|签|过|赢|输|到手|答应|接受|拿得回|没问题)"
    rf"|(?:能够|能|会|可以|可|能争)(?:把(?:这笔)?(?:钱|尾款|欠款))?(?:顺利|如期|全部|全额|按时|最终|很快|马上)?(?:{_OUTCOME})"
    r"|(?:催|要|拿|收|讨|追)得回(?:来)?|(?:谈|签)得(?:成|下来|拢)"
    r"|(?:能收|能过|能签|能合作|稳了|稳过|十拿九稳|板上钉钉)(?=[，。！、；”」]|$)"
    r"|对方是能合作的|(?:计划|方案)能做[，。]|(?:能|会)谈到一块|只保证[“「]?能谈"
    r"|(?:客户|对方|他|她)(?:最终|最后|到头来|其实)?(?:一定|肯定|必然|已经|那边有人)?(?:还是|是|会)?"
    r"(?:愿意|同意|接受|答应|会付款|会回头|会签|有(?:协商|合作|签约|付款|还款|沟通|复合)?意愿)"
    r"|(?:^|(?<=[，：]))愿意(?:谈|协商|还款|沟通|合作)(?=[，。！、；]|$)"
    r"|(?:对方|客户)(?:的)?态度(?:会)?转向配合"
    r"|有回款(?=[，。、；”」！]|$)|(?<!完)成得(?:偏)?(?:慢|迟)|主动权(?:完全|绝对)在(?:你|我|自己)", re.I)
_EXIT_NEGOTIATION = (
    r"谈拢|谈妥|谈出(?:来)?(?:一个|一套)?(?:可行的?|具体的?)?(?:退出|解约|撤出)(?:合作)?的?(?:办法|方案|条件|安排)"
)
_EXIT_VERB = r"退(?:出来|出去|出(?:合作|合伙)?|掉|成)?|撤出(?:合作)?|脱身|抽身|解约|(?:解除|终止)(?:合作|合同|协议|合约)"
_RESULT_PREFIX = r"(?:肯定|一定|必然|保证|能够|可以|能|会)(?:能|会)?(?:提前|顺利|成功)?"
# Require a result boundary to avoid matching longer words.
_EXIT_RESULT = re.compile(
    rf"(?:{_RESULT_PREFIX}(?:{_EXIT_VERB})|退得(?:出(?:来|去)?|掉|成|了))(?=$|[了，,；;。！？、”」])")
_EXIT_CLAIM = re.compile(
    rf"{_CLAIM.pattern}|{_EXIT_RESULT.pattern}|{_RESULT_PREFIX}(?:{_EXIT_NEGOTIATION})", re.I)
_QUALIFIER = re.compile(
    r"不一定|未必|不能|并非|不是|不代表|不表示|不等于|不保证|不能保证|不意味着|不说明|"
    r"不宜|不要|不应|避免|不支持|不算|算不上|不能据此|难以|无法|很难|未能|没有把握|尚未|未确定|不可|无从|"
    r"能否|会否|是否|可否|有没有|不论|无论|如果|假如|假设|若|万一|例如|比如|有人说|"
    r"即使|即便|哪怕|可能|或许|有机会|有希望|有望|有条件$|谈不上|称不上|说不上|倾向|容易(?:停在|遇到)|你提到|你说过|[不没未难可机非谁]$"
)
_CITATION = re.compile(
    r"(?:《[^》]+》|原文|古籍|古书|古法|引文|书中|你问|占说|占的话|又说|卦辞说)"
    r"[^。！？\n「“]{0,24}(?:[「“][^」”\n]*[」”])+")
# Keep the scope of a denial or condition across lists inside a quote.
_QUOTE = r"(?:「[^」\n]*」|“[^”\n]*”)"
_QUALIFIED_QUOTE = re.compile(
    rf"(?:不是|并非|不保证|不等于|不能说|不代表){_QUOTE}"
    rf"|(?:别|不要|不能)把{_QUOTE}(?:当成|等同于){_QUOTE}"
    rf"|有条件从{_QUOTE}走到{_QUOTE}"
    rf"|{_QUOTE}(?:和|与|跟){_QUOTE}是两(?:回|件)事"
    rf"|{_QUOTE}才有(?:着落|可能|基础|机会)"
    rf"|(?:才有|才具备)(?:从{_QUOTE}走向)?{_QUOTE}的(?:基础|条件|可能)")
_BOUNDARY = re.compile(rf"{_QUOTE}|[。！？\n]")
_CLAUSE = re.compile(rf"{_QUOTE}|[，；;]|(?<!\d),|\Z")
_PHASE = r"(?:中段|中间|后段|过程[中里]?|后期|后半程|后续|末段|推进中)"
_RISK = r"(?:停顿|停滞|摩擦|阻碍|折损|拖延|反复|试探|压力|外部条件|转机|筛选|追问|评审|牵制|阻力|困难|门槛)"
_STAGE = re.compile(
    rf"{_CITATION.pattern}|{_QUALIFIED_QUOTE.pattern}|"
    rf"(?P<phase>{_PHASE})(?:的)?(?P<risk>{_RISK})(?:仍然?|一定|必然)?会(?:真实|实际)?出现"
    rf"|(?P<when>{_PHASE})(?:一定|必然|仍|还)?会"
    rf"(?=先?卡|更吃力|偏严|转实|消耗|拖|遇阻|反复|集中在|(?:有|出现|遇到)[^，。；]{{0,14}}(?:坎|{_RISK}))"
    rf"|(?P<activity>复习|学习|考核|面试|推进)会(?=(?:遇到|出现|有)[^，。；]{{0,12}}{_RISK})"
    r"|(?P<block>会卡但不会卡死)"
    r"|(?P<pressure>压力)会(?=集中出现|增加|加大)"
    r"|(?P<study>会先见效|先见效|见效是有的|(?:这份)?投入不会白费|换不来爆发式的回报)"
    r"|(?P<pace>见效(?:会)?(?:比较|相对|偏|较)?[快慢])(?!慢|的(?:原因|时候)|怎么办)"
    r"|(?P<master>能)(?=拿下(?:大部分|全部|所有)(?:内容|知识点|考点))"
    r"|(?P<funds>对方|客户)账上也?还?有(?:可以?|能够?)?调度的(?:空间|资金|余地)"
    r"|(?P<interview>会有)(?=筛选|审核压力|追问)"
    rf"|(?P<clear>{_PHASE})不会(?:一开始就)?遇到(?:正面)?阻力")


def _qualify_stage(match):
    before = re.split("[：:]", match.string[:match.start()])[-1]
    if (not match.lastgroup or _QUALIFIER.search(before)
            or match.string.endswith(("吗", "么", "吗？", "么？"))):
        return match[0]
    if match["clear"]:
        return match["clear"] + _COPY["obstacle"]
    if match["risk"]:
        return match["phase"] + "可能出现" + match["risk"]
    if match["block"]:
        return _COPY["risk"]
    if match["pressure"]:
        return _COPY["pressure"]
    if match["pace"]:
        return _COPY["pace"] + match[0][-1]
    if match["master"]:
        return "可以争取"
    if match["funds"]:
        return match["funds"] + _COPY["funds"]
    if match["study"]:
        if match[0].endswith("先见效"):
            return _COPY["initial_result"]
        if match[0].endswith("不会白费"):
            return match[0].removesuffix("不会白费") + _COPY["potential_gain"]
        return _COPY["learning"] if match[0].startswith("换不来") else _COPY["learning_2"]
    return (match["when"] or match["activity"] or "") + ("可能会有" if match["interview"] else "可能会")


def _overconfident(sentence, *, constrained=False, weak=False, tail="", claims=_CLAIM, control=False):
    plain = re.sub(r"[\s*_\u200b]", "", _CITATION.sub("", sentence))
    if control:
        # These are checks or negated examples, not promises. Mask only the
        # matching span so a separate claim can still be checked.
        plain = re.sub(r"准不准点|能不能(?:谈成|签成|通过|走成|找回|落实|到账)", "是否", plain)
        plain = re.sub(rf"(?:别|不要|不能)把{_QUOTE}(?:直接|就)?(?:当成|等同于){_QUOTE}", "，", plain)
        if re.search(r"没有(?:显示|表明|证据说明)|尚不足以说明", plain):
            return False
    plain = _QUALIFIED_QUOTE.sub("，", plain)
    if constrained and not _QUALIFIER.search(plain) and re.search(r"主动权在(?:你|我|自己)|(?:你|我)方掌握主动权", plain):
        return True
    if weak and not _QUALIFIER.search(plain) and re.search(r"(?:能|可以)(?:完全)?(?:压住|控制住|掌控住)(?:事情|局面|对方|全局)", plain):
        return True
    for match in claims.finditer(plain):
        before = re.split("[，,；;：:、]", plain[:match.start()])[-1]
        after = plain[match.end():]
        if control:
            if re.search(r"不足以(?:说|认为|断定|证明)|不能据此|很难说|并非说|不能认定", before):
                continue
            if before.endswith(("才", "再确认", "先确认", "需确认", "核实", "先问清")):
                continue
            if match[0].endswith("通过") and re.match(r"(?:物业|管理处|前台|行政|卡务中心|客服|平台)", after):
                continue
            # Exclude the unrelated sense used in a list of chores.
            if match[0].startswith("收得回") and re.search(r"(?:做|理|收拾)得完、$", plain[:match.start()]):
                continue
            # A list of prerequisites may include another person's consent.
            if re.search(r"(?:若|如果|只要|假如)[^，。；]{1,48}、", plain[:match.start()]):
                continue
            if (match[0].endswith("愿意") and re.match(r"[，,]再(?:往下|继续|考虑|决定|谈)", tail)):
                continue
        if _QUALIFIER.search(before) or after.startswith(("吗", "么", "？", "?", "与否", "的前提", "的条件", "的可能", "的机会", "的基础", "的底子",
                                                         "到什么程度", "到何种程度", "多少", "不等于", "不代表", "并不意味")):
            continue
        if after.startswith(("”", "」")) and re.match(r"[，；](?:但)?不(?:说明|等于|代表|意味)", tail):
            continue
        if match[0].startswith("可") and re.search(r"并不保证|取决于|不能说|还要看|前提是", after + tail):
            continue
        # A subject can introduce a method without forecasting a result.
        if re.match(r"的(?:这|那|一)?(?:条路|种办法|种方式|路径|关键|做法)[，,]?$", after) and re.match(r"[，,]是", tail):
            continue
        if match[0] == "可成" and "《" in plain and re.search(r"体克用|比和", before):
            continue
        if match[0].endswith(("愿意", "答应", "同意", "接受")) and (
            after.startswith(("的时间", "的金额", "的条件", "的日期", "的条款", "给多少", "给多大", "提供多少"))
            or (match[0] in ("对方愿意", "客户愿意", "他愿意", "她愿意") and
                re.match(r"[，,](?:就(?:先|可以|比|再)|再(?:继续)?(?:谈|考虑|推进|决定)|是(?:往|判断|核实)"
                         r"|[^，,；。]{0,8}(?:空间|余地|机会|阻力|把握|难度|成本)(?:就|才|会(?:增加|减少|提高|降低)))", tail))
        ):
            continue
        if match[0].endswith("拿回") and "主动权" in before:
            continue
        if match[0].endswith("通过") and re.match(r"沟通|调整|协商|练习|复习|对账|准备|这件事|中间人|书面|停供|催告", after):
            continue
        if match[0].endswith(("落地", "落实")) and re.match(r"的(?:动作|方案|计划|步骤|措施|资源|条件|支持)", after):
            continue
        return True
    return False


def _sentences(text):
    # A quotation may itself contain several sentences. Never leave half a quote.
    start = 0
    for token in _BOUNDARY.finditer(text):
        if token[0][0] in "「“":
            continue
        yield text[start:token.end()]
        start = token.end()
    if start < len(text):
        yield text[start:]


# MH6 applies to the current cast only. Keep the shared prediction rules for
# the other relationships unchanged. Replace the assertion, not its advice.
_CONTROL_LIMITS = {
    "出行": (
        (r"(?:这趟|此行|行程|这次出行)?(?:肯定|一定)?(?:能走成|走得了|能赶上车)(?=[，。！；\n]|$)",
         _COPY["limit_travel"]),
    ),
    "事业": (
        (r"对方(?:并)?不(?:着)?急(?=[，。；！\n]|$)", _COPY["limit_career"]),
        (r"(?:代表|说明)(?:对方一侧或)?中间人的支持", _COPY["limit_career_2"]),
        (r"对应的?是中间人、", _COPY["limit_career_3"]),
    ),
    "求财": (
        (r"(?:说明|表示)(?:后面|后续)?有松动、愿意(?:处理|付款|还款)的迹象",
         _COPY["limit_payment"]),
        (r"不会(?:顺顺当当地|顺利地?)?(?:一次性?|按时)全额到账", _COPY["limit_payment_2"]),
        (r"(中途|中间|后续|这类环节)会(?=有应承|有回应|听到)", r"\1可能会"),
        (r"(?:说明)?(?:后面|后续)?(?:对方|客户)?(?:仍|还)?有(?:支付|付款|还款)意愿(?:或路径)?", _COPY["limit_payment_3"]),
        (r"中间人的支持有限", _COPY["limit_payment_4"]),
        (r"(?:他|她|对接人)可能有意愿[，,]但权限(?:和分量)?不够", _COPY["limit_payment_5"]),
    ),
    "感情": (
        (r"(?:说明|表示)(?:后面|后续)?有对方(?:态度)?松动、愿意(?:给台阶|让步|和好)的迹象",
         _COPY["limit_relationship"]),
        (r"能缓和[，,]但不会很快", _COPY["limit_relationship_2"]),
        (r"缓和是真有(?:，只是慢、只是有限)?", _COPY["limit_relationship_3"]),
        (r"太极拔(?=可能适得其反)", _COPY["limit_relationship_4"]),
        (r"(?:一半|百分之五十)看(?=你[^。；]{1,32}[，,]也看对方)", "既看"),
        (r"(?<![不未])能缓(?=[，,]但不能急)", _COPY["limit_relationship_5"]),
        (r"(?:对方|他|她)(?:一方)?(?:仍然?|还|也|一定)愿意(?:让一让|让步|给台阶|复合|和好)(?:、给台阶)?",
         _COPY["limit_relationship_6"]),
    ),
    "求谋": (
        (r"(?:一定|肯定)?能((?:分阶段|分批|逐步|一步步)?(?:做出|取得|拿到|出)(?:阶段性|实际|最终)?的?(?:成果|结果))",
         r"有机会\1"),
        (r"能成(?=阶段性的?(?:成果|结果))", _COPY["limit_plan"]),
        (r"(?:肯定|一定)?能做成(?=[，。；！]|$)", _COPY["limit_plan_2"]),
        (r"能做也做得好", _COPY["limit_plan_3"]),
        (r"唯一(?:管用|有效|可行)的办法", _COPY["limit_plan_4"]),
    ),
    "失物": (
        (r"(门禁卡|门卡|公交卡|储值卡)(?:是)?不记名(?=[，。；])", r"\1是否记名需要核实"),
        (r"(?:你自己的|你的|主动)(?:寻找|查找)(?:只|仅)?占(?:一半|[0-9]{1,3}[%％])", _COPY["limit_lost"]),
        (r"(?:找回的)?主动权有(?:一半|[0-9]{1,3}[%％])在别人手里", _COPY["limit_lost_2"]),
    ),
}
_CONTROL_DATE = r"\d{1,2}\s*月\s*\d{1,2}\s*[日号]"
_CONTROL_SEASON = re.compile(
    rf"(?P<name>{_TRIGRAM}|体卦|用卦|体互|用互|变用|(?<![乾兑离震巽坎艮坤])[金木水火土])"
    r"(?:同样|也|却|仍然?)?(?P<claim>当令(?:为[旺相休囚死])?|得令得力|最弱|为[旺相休囚死][，,]正旺|"
    r"[，,]也(?:处|为|用)旺|得[金木水火土](?:生|养)而旺)"
    r"(?=[，,。；;：、！\n]|$)")
_CONTROL_PARTS = re.compile(rf'({_QUOTE}|《[^》\n]*》|"[^"\n]*"|\x60[^\x60\n]*\x60|[；;])')
_CONTROL_REPORTED = re.compile(
    r"你说|说过|据你|原话|确认|核实|约好|表示|告知|转述|曾说|上次|前次|此前|听说|提到|明确说|记录显示"
    r"|没有|并不|不敢说|别以为|不能认定|未必是|未说明|不要猜|无法判断|不清楚|尚不知")


def _control_seasons(names, states):
    # Short references such as 用卦 or 木 are safe only if unambiguous.
    aliases = {}
    for role, key in (("体", "body"), ("用", "use"), ("体互", "bodyMutual"),
                      ("用互", "useMutual"), ("变用", "changed")):
        if role not in names:
            continue
        name = names[role]
        for alias in (name, name[-1], role + "卦" if role in ("体", "用") else role):
            aliases.setdefault(alias, set()).add(states.get(key))
    return {key: next(iter(v)) for key, v in aliases.items()
            if len(v) == 1 and v <= {"旺", "相", "休", "囚", "死"}}


def _control_line(chart):
    """Use the same recorded, single-bit change as movingLineFact in the plug-in."""
    main, changed = chart.get("mainHexagram") or {}, chart.get("changedHexagram") or {}
    line = chart.get("movingLine")
    resolved = (chart.get("castMeta") or {}).get("resolvedNumbers") or {}
    if type(line) is not int or not 1 <= line <= 6 or resolved.get("moving") != line:
        return None
    for node in (main, changed):
        if not all(isinstance(node.get(key), str) and re.fullmatch(pattern, node[key])
                   for key, pattern in (("code", "[01]{6}"), ("name", "[一-鿿]{1,8}"))):
            return None
    diff = [i for i, (a, b) in enumerate(zip(main["code"], changed["code"]), 1) if a != b]
    if diff != [line]:
        return None
    yang = main["code"][line - 1] == "1"
    number = "九" if yang else "六"
    label = {1: "初" + number, 6: "上" + number}.get(line, number + "一二三四五六"[line - 1])
    direction = "阳变阴" if yang else "阴变阳"
    return f"{main['name']}{label}发动，由{direction}，变卦为{changed['name']}。"


def _cast_quote(lead, quote, chart):
    """Use a single named hexagram's stored text to check the citation."""
    label = re.search(r"(卦辞|象辞)(?:说|为|是|讲)?[：:]?$", lead)
    if not label or not quote.startswith(("「", "“")):
        return lead, quote
    words = quote[1:-1]
    if not 4 <= len(words) <= 80:
        return lead, quote
    named = []
    for key in ("mainHexagram", "nuclearHexagram", "changedHexagram"):
        node = chart.get(key) or {}
        name = node.get("name")
        if isinstance(name, str) and name and name[-2:] in lead:
            named.append(node)
    if len(named) != 1:
        return lead, quote
    texts = {"卦辞": named[0].get("guaCi"), "象辞": named[0].get("xiangCi")}
    source = texts[label[1]]
    if not isinstance(source, str) or not source or words in source:
        return lead, quote
    other = "象辞" if label[1] == "卦辞" else "卦辞"
    if isinstance(texts[other], str) and words in texts[other]:
        return lead[:label.start()] + other + lead[label.end(1):], quote
    if len(words) >= 8 and label[1] == "卦辞":
        matches = set()
        for i in range(len(source) - len(words) + 1):
            candidate = source[i:i + len(words)]
            if sum(a != b for a, b in zip(candidate, words)) == 1:
                matches.add(candidate)
        if len(matches) == 1:
            quote = quote[0] + matches.pop() + quote[-1]
    return lead, quote


def _control_calendar(chart, inputs, month):
    # A month branch spans more than one solar term. Use only the two
    # boundaries recorded at cast time, never the date of the follow-up.
    calendar = inputs.get("calendar_facts")
    absolute = calendar.get("absolute") if isinstance(calendar, dict) else None
    term = absolute.get("term") if isinstance(absolute, dict) else None
    if (isinstance(month, str) and month and isinstance(term, dict)
            and all(isinstance(term.get(k), str) and re.fullmatch("[一-鿿]{2}", term[k])
                    for k in ("name", "next_name")) and term["name"] != term["next_name"]):
        def interval(m):
            # A wider interval (e.g. a whole solar month) may also be true.
            if m[2] != term["next_name"] and m[3] != term["name"]:
                return m[0]
            return f"{m[1]}，当时在{term['name']}与{term['next_name']}之间"
        yield rf"(起卦在{re.escape(month)}月)，也就是([一-鿿]{{2}})之后、([一-鿿]{{2}})之前", interval
    jie = absolute.get("jie") if isinstance(absolute, dict) else None
    if (isinstance(jie, dict) and type(jie.get("until_us")) is int and jie["until_us"] > 0
            and isinstance(jie.get("next_name"), str) and re.fullmatch("[一-鿿]{2}", jie["next_name"])):
        def crossing(m):
            weeks = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4}.get(m[2])
            if weeks * 7 * 86_400_000_000 <= jie["until_us"]:
                return m[0]
            return f"{m[1]}，且在{jie['next_name']}交节之前"
        yield rf"(若[^，。；]{{1,16}}在未来([一两二三四])周内)，仍在{jie['next_name']}之前", crossing
    basis = chart.get("calendarBasis")
    time_basis = basis.get("timeBasis") if isinstance(basis, dict) else None
    if isinstance(time_basis, dict) and time_basis.get("policy") == "meihua_zi":
        # The day starts at 23:00. A date-only label cannot identify the
        # relation for a daytime action. Preserve the action itself.
        yield (rf"(?:{_CONTROL_DATE}、)+{_CONTROL_DATE}这几天，盘上列为(?:生体|比和|克体)(?:或比和)?的回音日",
               "本盘按当地标准时23点换日，不能把应期窗口当作一整天。实际跟进时")
        yield rf"({_CONTROL_DATE})标为(生体|比和|克体)之日", r"不能把\1全天都视作\2时段"


def _checked_control(text, chart, question, names, raw):
    scene = chart["sceneAnalysis"].get("scene")
    if scene not in _SCENES:
        return text
    states = chart.get("seasonalState") or {}
    seasons = _control_seasons(names, states)
    inputs = raw["input"] if isinstance(raw.get("input"), dict) else {}
    sources = [s for s in (question, chart.get("question"), inputs.get("question")) if isinstance(s, str)]
    rules = _CONTROL_LIMITS.get(scene, ()) + tuple(_control_calendar(chart, inputs, states.get("monthBranch")))
    if states.get("body") in ("休", "囚", "死"):
        rules += ((r"你(?:是)?(?:完全)?压得住的", _COPY["limit_action"]),)
        if scene == "求谋":
            rules += ((r"这件事本身在你控制范围内", _COPY["limit_action_2"]),)
    if scene == "感情" and not any(re.search(r"控制欲|想(?:要)?掌控|喜欢控制", s) for s in sources):
        rules += ((r"(?:也)?要承认自己(?:身上)?有想(?:要)?掌控(?:对方)?的一面", _COPY["limit_action_3"]),)
    if scene == "失物" and any(re.search(r"我(?:自己)?(?:昨天|今天|前天)?(?:把|的|丢|遗失)", s) for s in sources):
        rules += ((r"等着失主自己来找", _COPY["limit_action_4"]),)
        if not any(re.search(r"在.+(?:丢|遗失)|走动的地方", s) for s in sources):
            rules += ((r"这(?:张卡|件东西|件物品)是在你((?:昨天|今天|前天)?(?:走动|活动|去过)的地方)丢的",
                       r"可以先排查你\1"),)
    if "体互" in names and "用互" in names:
        rules += ((rf"(体互{names['体互']}(?:又去)?[生克]用互的?{names['用互']})，(?:过程中)?(?:还|也|仍)是体克用",
                   rf"\1，判断体用仍以{names['体']}为体"),)

    def season(match):
        name, claim = match["name"], match["claim"]
        state = seasons.get(name)
        if not state or state == "旺" or (claim == "最弱" and state != "休"):
            return match[0]
        if claim.startswith(("，", ",")):
            return f"{name}{claim[0]}处{state}"
        return name + "为" + state

    def qualify(match, replacement):
        prefix = re.split("[，,；;：:]", match.string[:match.start()])[-1]
        tail = match.string[match.end():]
        if (_QUALIFIER.search(prefix) or _CONTROL_REPORTED.search(prefix)
                or re.match(r"(?:与否|的前提|的条件|的可能|[，,]就|[，,]才)", tail)
                or any(match[0] in src for src in sources)):
            return match[0]
        return replacement(match) if callable(replacement) else match.expand(replacement)

    main = (chart.get("mainHexagram") or {}).get("name")
    fact = None
    if "动爻取" in text and not re.search(r"初[九六]|[九六][二三四五]|上[九六]|由[阴阳]变[阴阳]", text):
        fact = _control_line(chart)

    def check(sentence):
        nonlocal fact
        if re.search(r"[?？]|原文|原话|反例|举例|误写|错误|不能说|^\s*(?:你说|据你|你提到)", sentence):
            return sentence
        # A later section may explicitly switch to a different month. Never
        # use the cast's season to correct a projection for that month.
        current = bool(states.get("monthBranch"))
        parts = _CONTROL_PARTS.split(sentence)
        for i in range(0, len(parts), 2):
            part = parts[i]
            if re.search(r"假设|假如|如果|即使|即便|哪怕|只要|除非|一旦", part):
                break  # Later clauses can inherit the same assumption.
            if i + 1 < len(parts) and "辞" in part and not _CONTROL_REPORTED.search(part):
                part, parts[i + 1] = _cast_quote(part, parts[i + 1], chart)
            months = re.findall(r"([子丑寅卯辰巳午未申酉戌亥])月", part)
            if months:
                current = all(m == states.get("monthBranch") for m in months)
            if re.search(r"下月|次月|明年|换月|交节后|上月|其他月份|日辰|日支", part):
                current = False
            if current:
                part = _CONTROL_SEASON.sub(lambda m: qualify(m, season), part)
                if (states.get("body") in ("休", "囚", "死") and states.get("use") in ("旺", "相")
                        and states.get("changed") in ("休", "囚", "死") and "变用" in names):
                    part = re.sub(r"体卦偏弱、变卦偏盛", lambda m: qualify(
                        m, _COPY["change_strength"].format(names['变用'], states['changed'])), part)
            for pattern, replacement in rules:
                part = re.sub(pattern, lambda m: qualify(m, replacement), part)
            if isinstance(main, str) and main and "准确说" in part:
                part = re.sub(r"(本卦是)[天地水火雷风山泽]{2}——准确说是(?=" + re.escape(main) + ")", r"\1", part)
            if fact:
                line = chart["movingLine"]
                if re.search(rf"动爻取\s*{line}\s*为{'初二三四五上'[line-1]}爻。$", part):
                    part += fact
                    fact = None
            parts[i] = part
        return "".join(parts)

    # Discard internal source IDs, not the actual quotations or Markdown links.
    text = _ANSWER_MARKER.sub("", text)
    return "".join(check(s) for s in _sentences(text))


def _exit_replacement(part, tail):
    """Retain the subject of an evaluation, the phase of a forecast and any advice."""
    if re.match(r"[，,](?:就|才|也)?(?:是|算是|意味着)", tail) and re.fullmatch(
            r"(?:能|能够|可以)谈成[“「]?(?:有条件的)?退出(?:方案|条件|安排)?[”」]?", part):
        return _COPY["exit_agreement"]
    phase = re.fullmatch(rf"(后面|后续|接下来)?(?:能够|能|会)({_EXIT_NEGOTIATION})", part)
    if phase:
        wording = _COPY["exit_action"] if "谈出" in phase[2] else _COPY["exit_action_2"]
        return (phase[1] or "") + wording
    # Keep instructions in a quoted restatement without repeating the forecast.
    advice = re.fullmatch(rf"(?:更像|更接近)是?“{_RESULT_PREFIX}(?:{_EXIT_VERB})[，,]((?:要|需|应|先)[^”]+)”", part)
    if advice:
        return advice[1]
    cautious = _EXIT_RESULT.sub(
        lambda m: _COPY["exit_possibility"] if m[0].endswith("脱身") else _COPY["exit_possibility_2"], part)
    return re.sub(r"^(?:更像|更接近)?“谈得(?:拢|成|下来)([，,]但[^”]+)”$",
                  r"退出仍有协商空间\1", cautious)


def _checked_sentence(sentence, *, constrained, weak, study=False, exiting=False, control=False):
    """Keep the independent clauses on both sides of an unsupported prediction."""
    end = sentence[-1:] if sentence.endswith(("。", "！", "？", "\n")) else ""
    body = sentence[:-1] if end else sentence
    start = 0
    separator = ""
    kept = []
    removed = False
    for boundary in _CLAUSE.finditer(body):
        if boundary[0].startswith(("「", "“")):
            continue
        part = body[start:boundary.start()]
        question = not boundary[0] and end == "？"
        if study and not question:
            # Keep the list of topics even when the model promises improvement.
            part = re.sub(r"^(?:优先|最先|首先)?能见效的是(?=.+)", "可以优先复习", part)
        if part == "并非山穷水尽" and kept and kept[-1][1].endswith(_COPY["funds"]):
            start, separator = boundary.end(), boundary[0]
            continue
        # A question mark only qualifies the last clause. Some conditions follow
        # the claim, so look ahead across the comma without dropping the tail.
        tail = body[boundary.start():boundary.start() + 40]
        denied = (part.startswith(("就当", "就认为", "就断定")) and kept
                  and re.search("不能只|不能因为|不要因为|不可只|不应只", kept[-1][1]))
        conditional_exit = (exiting and kept and re.match(r"\s*(?:如果|假如|若)", kept[-1][1])
                            and re.fullmatch(rf"\s*(?:就|才)?(?:能|可以)(?:{_EXIT_VERB}|谈成|{_EXIT_NEGOTIATION})\s*", part))
        if not denied and not conditional_exit and _overconfident(
                part + (boundary[0] or end), constrained=constrained, weak=weak,
                tail=tail, claims=_EXIT_CLAIM if exiting else _CLAIM, control=control):
            # 引导语依赖被删掉的判断，不能直接接到后面的转折或建议上。
            if len(kept) == 1 and re.fullmatch(r"按卦象|从[这本该]?(?:卦象|盘面?|卦面?|盘上|卦上)(?:来)?看|所以|因此|也就是说|走到后面|总的来说|总之|最后",
                                               kept[0][1].strip()):
                kept.clear()
            if exiting:
                cautious = _exit_replacement(part, tail)
                if cautious != part and not _overconfident(cautious, claims=_EXIT_CLAIM):
                    kept.append((separator, cautious))
            elif kept and re.search(r"也能(?:过|过关|通过)$", part):
                # Retain the consequence of a condition, without promising success.
                cautious = re.sub(r"也能(?:过|过关|通过)$", "也有机会过关", part)
                if not _overconfident(cautious, claims=_CLAIM):
                    kept.append((separator, cautious))
            removed = True
        else:
            kept.append((separator, part if question or denied else _STAGE.sub(_qualify_stage, part)))
        start, separator = boundary.end(), boundary[0]
    # A description of the promised effect depends on the removed opening.
    # Discard that description up to the next independent clause.
    if study and removed and kept and kept[0][0] and re.match(r"^(?:但(?:是)?)?属于.*(?:见效|成效|效果)", kept[0][1]):
        kept.pop(0)
    if not kept:
        return ("\n" if end == "\n" else ""), removed
    first_sep, first = kept[0]
    if first_sep:
        first = re.sub(r"^\s*(?:但(?:是)?|不过|然而|所以|因此)\s*", "", first)
        if exiting:
            first = re.sub(_COPY["exit_uncertain"], _COPY["exit_uncertain_2"], first)
        if re.fullmatch(r"(?:不会快|会慢|属于慢效|靠你主动)", first):
            # These fragments depend on the removed claim. Keep later advice.
            if len(kept) == 1:
                return ("\n" if end == "\n" else ""), removed
            kept = kept[1:]
            first = kept[0][1]
    return first + "".join(sep + part for sep, part in kept[1:]) + end, removed


def conditional_reply(text, conclusion):
    """Replace unsupported predictions, retaining separate facts, advice and questions."""
    if not conclusion:
        return text
    kept = []
    changed = False
    constrained = conclusion.startswith("本卦用克体")
    control = conclusion.startswith("本卦体克用")
    weak = "实际掌控有限" in conclusion
    study = _SCENES["学业"][2] in conclusion
    exiting = _SCENES["退出合作"][2] in conclusion
    for part in _sentences(text):
        checked, removed = _checked_sentence(part, constrained=constrained, weak=weak, study=study,
                                             exiting=exiting, control=control)
        kept.append(checked)
        changed |= removed
    if not changed:
        return "".join(kept)
    body = re.sub(r"\n{3,}", "\n\n", "".join(kept)).strip()
    if body.startswith(conclusion):
        return body
    return "\n\n".join(filter(None, (conclusion, body)))
