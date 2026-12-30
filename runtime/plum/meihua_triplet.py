"""Parse ordered, explicit three-number instructions from the original user turn."""

import re
import unicodedata


class AmbiguousTriplet(ValueError):
    """The user mentioned a triplet but did not identify a unique final value."""


_DIGITS = "零一二三四五六七八九"
_NUM = r"(?:[0-9]{1,13}|[一二三四五六七八九]?十[一二三四五六七八九]?|[一二两三四五六七八九])"
_SEP = r"(?:\s*[,、和与及]\s*|\s+)"
_THREE = r"(?:三|3)个?数(?:字)?"
_EDIT = r"(?:改报|改用|换成|换为|(?:更正|纠正|修正|修改|改)[为成回]?)"
_LEAD = re.compile(
    rf"(?:(?P<index>第\s*[一二三123]\s*(?:个(?:数(?:字)?)?|数字?|位))"
    rf"\s*(?:(?:从|由)\s*(?P<old>{_NUM})\s*)?(?:请)?{_EDIT}"
    rf"|(?P<change>{_EDIT})\s*(?:报)?(?:{_THREE}|数)?"
    rf"|(?P<three>(?:报)?{_THREE})(?:起卦)?\s*[,、]?"
    r"|(?P<report>(?<![汇申财])报数?)"
    r"|(?P<group>第[一二三四五六七八九十0-9]+组)|(?P<use>用|取|以|按)|(?P<bare>^))"
    r"\s*(?:分别)?(?:是|为)?\s*:?\s*[\[(]?\s*(?=[0-9一二两三四五六七八九十+-])"
)
_VALUES = re.compile(rf"({_NUM}){_SEP}({_NUM}){_SEP}({_NUM})")
_SINGLE = re.compile(_NUM)
_BACKGROUND = re.compile(r"\s*(?:[年月日号点分秒元万亿%块周天]|个(?:月|星期)|时(?!辰)|[.:/-]\s*\d)")
_CAST = re.compile(r"\s*[\])]?\s*(?:这三个数|这三数)?(?:来)?(?:报数|起卦|起一卦)")
_EXTRA = re.compile(rf"\s*[\])]?(?:\s*[,、]?\s*(?:或者?|还是)\s*|{_SEP})(?P<num>{_NUM})(?![0-9])")
_NEGATED = re.compile(r"(?:不要|不用|无需|不必|别|不|勿)\s*再?\s*(?:把|将)?\s*$")
_LAST = re.compile(r"以最后(?:一次|一组)(?:的)?(?:报数|数字|三数)?为准")


def _number(s):
    if s.isascii():
        value = int(s)
    elif "十" in s:
        tens, units = s.split("十")
        value = 10 * _DIGITS.index(tens or "一") + _DIGITS.index(units or "零")
    else:
        value = _DIGITS.index(s.replace("两", "二"))
    if not 1 <= value <= 10**12:
        raise AmbiguousTriplet
    return value


def explicit_triplet(message):
    """Return three numbers in user order, or None if the turn has no such instruction."""
    text = " ".join(unicodedata.normalize("NFKC", message).split())
    groups = []
    end = 0
    for mark in _LEAD.finditer(text):
        if mark.start() < end or _NEGATED.search(text, end, mark.start()):
            continue
        if mark["group"] and not groups and not re.search(r"起卦|报数|三数", text):
            continue
        if mark["index"] and not groups:
            continue  # A two-number correction belongs to the pair parser.
        match = (_SINGLE if mark["index"] else _VALUES).match(text, mark.end())
        if not match or _BACKGROUND.match(text, match.end()):
            if mark["change"] and (value := _SINGLE.match(text, mark.end())) and _BACKGROUND.match(text, value.end()):
                continue  # e.g. “见面改为3点” is not a correction to the cast.
            if mark["three"] or (groups and (mark["index"] or mark["change"])):
                raise AmbiguousTriplet
            continue
        if (mark["use"] or mark["bare"] is not None) and not _CAST.match(text, match.end()):
            if mark["use"] or not re.fullmatch(r"\s*[\])]?[。!]?", text[match.end():]):
                continue
        # “报12和18，一起创业” contains a question after the pair, not a third operand.
        if mark["report"] and not match[3].isascii() and re.match(r"[起直方人家]", text[match.end():]):
            continue
        end = match.end()
        extra = _EXTRA.match(text, end)
        if re.match(r"[0-9十百千万]", text[end:]):
            raise AmbiguousTriplet
        if extra and not _BACKGROUND.match(text, extra.end()):
            # A question can start with 一起 or 两人.
            if extra["num"].isascii() or not re.match(r"[\u4e00-\u9fff]", text[extra.end():]):
                raise AmbiguousTriplet
        if mark["index"]:
            if len(set(groups)) != 1:
                raise AmbiguousTriplet
            pos = _number(re.search(r"[一二三123]", mark["index"])[0]) - 1
            revised = list(groups[-1])
            if mark["old"] and _number(mark["old"]) != revised[pos]:
                raise AmbiguousTriplet
            revised[pos] = _number(match[0])
            groups = [tuple(revised)]
        else:
            if mark["change"]:
                groups.clear()
            groups.append(tuple(map(_number, match.groups())))
    if len(set(groups)) > 1 and not _LAST.search(text, end):
        raise AmbiguousTriplet
    return list(groups[-1]) if groups else None
