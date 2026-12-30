"""Offline primary-text references and explicit rule-to-passage links."""
from functools import lru_cache
import json
from pathlib import Path
from .assets import asset, load_json
from .classic_translation import translation_for

ROOT=Path(__file__).resolve().parent
_INDEX = load_json("annotations/passage-index.json")
PASSAGES = {
    key: ("一二三".index(item["volume"].removeprefix("卷")) + 1, item["section"], item["summary"])
    for key, item in _INDEX["passages"].items()
}
RULE_LINKS = _INDEX["rule_links"]


@lru_cache(maxsize=1)
def corpus():
    return json.loads(asset(ROOT/'library/corpus.json').read_text())

def page(title):
    pages=corpus()['pages']
    if title in pages:return pages[title]
    if title.endswith('/恒') and title[:-1]+'恆' in pages:return pages[title[:-1]+'恆']
    raise KeyError('本地原文缺失：'+title)


def metadata(p, book, chapter, volume=None):
    author = _INDEX["classic_author"] if book == "周易" else _INDEX["author"]
    if volume:
        for number, label in enumerate("一二三", 1):
            volume = volume.replace(f"卷{number}", f"卷{label}")
    return {"book": f"《{book}》", "author": author, "volume": volume, "entry": chapter,
            "edition": _INDEX["edition"], "source": _INDEX["source"]}


def passage(key):
    item = _INDEX["passages"][key]
    section = item["section"]
    p = page(item["page"])
    text = p["sections"][section]
    excerpt = item.get("excerpt") or text.splitlines()[0]
    if excerpt not in text:
        raise ValueError("Passage index does not match the installed corpus")
    if key=='time_images':
        lines=text.splitlines(); selected=[]
        trigram=None
        for line in lines:
            if line in [t+'卦' for t in '乾坤震巽坎離艮兌']:trigram=line
            if '時序：' in line:selected.append(trigram+'：'+line)
        excerpt='\n'.join(selected)
        text=excerpt
    return {"id":"mh:"+key,"title":f'《梅花易数》·{section}',"excerpt":excerpt,
            "full_text":text,"plain_language":translation_for('mh:'+key,text),"plain_language_kind":"逐段白话释义",
            "source_info": metadata(p, _INDEX["book"][1:-1], section, item["volume"]),"source":"古籍转录正文",
            "uses":[],"material_kind":"classic"}
