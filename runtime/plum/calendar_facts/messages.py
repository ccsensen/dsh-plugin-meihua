_MESSAGES = {
    "AMBIGUOUS_LOCAL_TIME": "{subject}地在这个钟点发生回拨，请确认是第一次还是第二次，或提供当时的 UTC 偏移。",
    "NONEXISTENT_LOCAL_TIME": "{subject}地的民用钟跳过了这个钟点，请核对原报时间和{subject}时区。",
    "OFFSET_ZONE_MISMATCH": "{subject}地在这个钟点的合法 UTC 偏移与所报偏移不符。",
    "FOLD_MISMATCH": "所报重复钟点序号与合法时刻或所报偏移不符。",
    "INVALID_DATE": "所报历法中没有这个{subject}日期，请核对年月日和闰月。",
    "TIMEZONE_REQUIRED": "请补充{subject}城市或{subject}时所在的时区，才能确定当地时间。",
    "INVALID_TIMEZONE": "所填{subject}时区无法识别，请改填{subject}城市或标准时区名称。",
    "INVALID_FORMAT": "{subject}时间的写法无法识别，请按年月日和钟点重新填写。",
    "INVALID_CLOCK": "所报{subject}钟点不是有效时间，或与所选的时间精度不符，请核对小时和分钟。",
    "INVALID_OFFSET": "所报 UTC 偏移不是有效数值，请核对，或改填{subject}城市。",
    "OFFSET_REQUIRED": "这个{subject}时刻需要同时给出当时的 UTC 偏移，请补充，或改填{subject}城市。",
    "CLOCK_BASIS_CONFLICT": "同一个{subject}钟点不能既标为已换算的标准时间、又标为真太阳时，请只保留一种。",
    "LONGITUDE_REQUIRED": "按真太阳时换算需要{subject}地经度，请补充{subject}城市。",
    "INVALID_LONGITUDE": "{subject}地经度不是有效数值，请核对，或改填{subject}城市。",
    "CALENDAR_OUT_OF_RANGE": "{subject}时间超出历表覆盖的年份范围，暂时无法排盘。",
}
# Reasons a caller can only cause by a programming error still get plain words:
# a bare reason code must never reach a user or the model as the explanation.
_FALLBACK = "{subject}时间信息未能核对，请检查所填的日期、钟点和{subject}地。"


def messages(subject):
    return {code: value.format(subject=subject) for code, value in _MESSAGES.items()}, _FALLBACK.format(subject=subject)
