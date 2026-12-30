import re
from . import horary_timing

HORARY_NAMES = {"meihua": ("梅花",)}
MATTER_SCOPES = ("specific_matter", "life_general")

PRESENTATION_SCOPE = "current_focus_separate_section"

PRESENTATION_STATEMENT = ("此盘是人生泛问下经用户点名而起的此刻关注盘：只回答此刻关注的这件事，"
                          "在叙述中点明是就此事所起之课，不作人生领域或年度证据，不必单列一节。")

SCOPE_REQUIRED_MESSAGE = "请填写 matter_scope，问事盘只为用户提出的一件具体事项（specific_matter）起盘。"

GENERAL_QUESTION_MESSAGE = "人生、阶段或多年走势的泛问不在此工具范围内，问事盘只答一件具体事项。"

GENERAL_LIMIT_MESSAGE = ("本轮已经用 life_general 起过一张问事盘，每轮最多一张。请沿用已起的盘，"
                         "或请用户提出一件具体事项后用 specific_matter 起课。")

HORARY_SCOPE_ERRORS = {
    "MATTER_SCOPE_REQUIRED": (SCOPE_REQUIRED_MESSAGE, 400),
    "HORARY_NOT_FOR_GENERAL_QUESTION": (GENERAL_QUESTION_MESSAGE, 403),
    "HORARY_LIFE_GENERAL_LIMIT": (GENERAL_LIMIT_MESSAGE, 409),
}

ANSWER_SCOPE_EXCLUSIONS = (
    "人生或多年走势", "跨年的季节窗口", "推定婚期", "用本命盘筛日子",
)
ANSWER_SCOPE_STATEMENT = ("只回答所问的这一件事，不由此盘推人生或多年走势、给跨年季节窗口、推定婚期或用本命盘筛日子。"
                          "择日另用择日对照工具。")

def presentation_fields(context):
    """Label derived from the stored context; the stored provider result is never edited."""
    if isinstance(context, dict) and context.get("matter_scope") == "life_general":
        return {"presentation_scope": PRESENTATION_SCOPE, "presentation_statement": PRESENTATION_STATEMENT}
    return {}

def answer_scope_fields(context):
    matter = context.get("matter") if isinstance(context, dict) else None
    return {"answer_scope": {"matter": matter, "only_this_matter": True,
                             "not_from_this_chart": list(ANSWER_SCOPE_EXCLUSIONS),
                             "statement": ANSWER_SCOPE_STATEMENT}}

def horary_scope_error(context, turn_message, *, allow_life_general, system="meihua"):
    """Check the declared scope and the verbatim request for a named system."""
    scope = context.get("matter_scope") if isinstance(context, dict) else None
    if scope not in MATTER_SCOPES:
        return "MATTER_SCOPE_REQUIRED"
    if scope == "life_general":
        quote = context.get("user_request_quote")
        if (not allow_life_general or not isinstance(quote, str) or not quote.strip()
                or not isinstance(turn_message, str) or quote not in turn_message):
            return "HORARY_NOT_FOR_GENERAL_QUESTION"
        if not (any(name in quote for name in HORARY_NAMES[system])
                or re.search(rf"(?<![a-z]){system}(?![a-z])", quote.lower())):
            return "HORARY_NOT_FOR_GENERAL_QUESTION"
    return None

TIMING_QUOTE_ERROR = "stated_timeframe.quote 须逐字取自本轮用户原话或同一事项已核验的时间原话"

def normalize_timing_quote(raw, system):
    """Validate timing and return the verbatim excerpt, if supplied."""
    timing = horary_timing.normalize_input(raw, system)
    if timing["stated_timeframe"] is None:
        return None
    quote = raw["stated_timeframe"]["quote"]
    if len(quote.strip()) < 2:
        raise horary_timing.TimingInputError("stated_timeframe.quote 至少需要两个字。")
    return quote
