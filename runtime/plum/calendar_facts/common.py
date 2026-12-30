"""Wire primitives. All instants and elapsed times are integer microseconds."""
import hashlib
import json
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
TICK = timedelta(microseconds=1)
HOUR = 3_600_000_000
DAY = 24 * HOUR
STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"


class CalendarError(ValueError):
    def __init__(self, reason, **details):
        super().__init__(reason)
        self.code = "INVALID_INPUT"
        self.reason = reason
        self.details = details


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)


def content_id(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def instant(dt):
    return (dt - EPOCH) // TICK


def utc(us):
    return EPOCH + us * TICK


def wall_us(dt):
    return instant(dt.replace(tzinfo=UTC))


def iso_wall(us):
    return utc(us).replace(tzinfo=None).isoformat()


def identify(data):
    return {**data, "id": content_id(data)}
