"""Read saved complete paragraph translations; runtime never calls a provider."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from .assets import asset

ROOT=Path(__file__).resolve().parent

def source_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()

@lru_cache(maxsize=1)
def translations():
    return json.loads(asset(ROOT/'library/classic-translations.json').read_text())

def translation_for(material_id,text):
    record=translations()['items'][material_id]
    if record['source_sha256']!=source_hash(text):raise ValueError('白话释义与原文版本不一致：'+material_id)
    return record['plain_language']
