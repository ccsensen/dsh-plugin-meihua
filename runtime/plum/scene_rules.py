"""问事场景只解释既有体用关系，不参与起卦、旺衰定级或应期计算。"""

from .assets import load_json, reading_copy

_COPY = reading_copy("scene")

TEMPLATE_SCENES = {
    "cooperation_sign": "事业", "cooperation_exit": "事业", "interview_pass": "事业",
    "relationship_repair": "感情", "payment_collect": "求财", "lost_item_find": "失物",
}

# 场景释义为项目解释规则，不作为古籍原文引用。
_SCENE_DATA = load_json("rules/scene-meanings.json")
SCENES = _SCENE_DATA["meanings"]

_STAGES = (("use", "用卦", "use"), ("body_mutual", "体互", "bodyMutual"),
           ("use_mutual", "用互", "useMutual"), ("changed", "变用卦", "changed"))
_COMMON = _SCENE_DATA["common"]


# Role labels describe the current request.
_SCENE_ROLES = _SCENE_DATA["roles"]
# Preserve reference links separately from generated labels.
_CONTROL_SOURCES = load_json("annotations/scene-references.json")


def _control(scene, stage, label, body, other):
    body_role, use_role = _SCENE_ROLES[scene]
    if stage != "use":
        use_role = {"body_mutual": "内部条件", "use_mutual": "外部条件", "changed": "后续条件"}[stage]
    strong_body = body in ("旺", "相")
    strong_other = other in ("旺", "相")
    if strong_body and not strong_other:
        balance = "体强用弱"
    elif strong_body:
        balance = "体用俱强"
    elif strong_other:
        balance = "体弱用强"
    else:
        balance = "体用俱弱"

    condition = _SCENE_DATA["balance"][balance]
    # Keep each stage separate.
    if scene == "感情":
        condition = _SCENE_DATA["relationship"][balance]
    elif scene == "求财" and not strong_body:
        condition += _SCENE_DATA["weak_wealth_note"]
    source = _CONTROL_SOURCES.get(scene) if stage == "use" else None
    return {
        "bodyRole": body_role, "otherRole": use_role, "balance": balance,
        "basis": _COPY["balance"].format(body, label, other),
        "condition": condition,
        "reference": source,
    }


# Role and capacity are independent inputs.
EFFORT_ROLES = {"自主安排": "主动投入", "必要承担": "必要成本", "被动承受": "被动损耗"}
if not set(EFFORT_ROLES.values()) <= _SCENE_DATA["effort_suffix"].keys():
    raise ValueError("Incomplete effort descriptions")
# Preserve missing role data.
_EFFORT = _SCENE_DATA["effort"]
_CAPACITY = _SCENE_DATA["capacity"]


def _effort(scene, role, body, stage):
    resource, default, active, cost, loss = _EFFORT[scene]
    actual = role or default
    kind = EFFORT_ROLES[actual]
    example = {"自主安排": active, "必要承担": cost, "被动承受": loss}[actual]
    capacity, condition = _CAPACITY[body]
    body_role, other_role = _SCENE_ROLES[scene]
    if stage != "use":
        other_role = {"body_mutual": "内部条件", "use_mutual": "外部条件", "changed": "后续条件"}[stage]
    detail = {"type": kind, "bodyRole": body_role, "otherRole": other_role,
              "resource": resource, "role": actual, "source": "effort_role" if role else "scene_hint",
              "capacity": capacity, "bodySeason": body}
    if role:
        meaning = _COPY["effort"].format(resource, kind, example)
    else:
        meaning = _COPY["possible_effort"].format(example, kind)
    meaning += _SCENE_DATA["effort_suffix"][kind]
    return detail, meaning, condition


# Mutual positions share a stage.
_PHASE = {"use": 0, "body_mutual": 1, "use_mutual": 1, "changed": 2}
_PHASE_NAMES = ("当前", "过程", "后续")


def _harmony(stage, key, states, readings):
    body, other = states["body"], states[key]
    strong = body in ("旺", "相") and other in ("旺", "相")
    weak = body not in ("旺", "相") and other not in ("旺", "相")
    if strong:
        balance = "双方旺相"
    elif weak:
        balance = "双方偏弱"
    else:
        balance = "强弱不一"
    condition = _SCENE_DATA["balance"][balance]
    constraints = []
    for target, label, state in _STAGES:
        if _PHASE[target] < _PHASE[stage] or readings[target] != "用克体":
            continue
        strength = "较强" if states[state] in ("旺", "相") else "有限"
        constraints.append({"stage": target, "label": label, "season": states[state],
                            "phase": _PHASE_NAMES[_PHASE[target]], "strength": strength})
    for phase in ("过程", "后续"):
        pressures = [_COPY["pressure"].format(r['label'], r['strength']) for r in constraints if r["phase"] == phase]
        if pressures:
            condition += f"，{phase}有" + "、".join(pressures)
    return {"balance": balance, "bodySeason": body, "otherSeason": other,
            "constraints": constraints}, condition


def scene_for_view(chart, requested=None, effort_role=None):
    """旧盘按已存场景补充解释，不重起或覆盖历史记录。"""
    saved = chart.get("sceneAnalysis") or {}
    scene = requested or saved.get("scene")
    if scene is None and any(r.get("relation") == "比和" for r in chart.get("interactionReadings") or []):
        return analyze_scene(chart, None)
    if not isinstance(scene, str) or scene not in SCENES:
        return None
    if not effort_role and scene == saved.get("scene"):
        effort_role = saved.get("effortRole")
    return analyze_scene(chart, scene, effort_role)


def analyze_scene(chart, scene, effort_role=None):
    """按原体逐项分析，旧盘资料不足时不推测缺失的阶段。"""
    if scene is not None and scene not in SCENES:
        return None
    if effort_role is not None and (not isinstance(effort_role, str) or effort_role not in EFFORT_ROLES):
        return None
    states = chart.get("seasonalState") or {}
    readings = {r["stage"]: r["relation"] for r in chart.get("interactionReadings") or []}
    if states.get("body") not in _CAPACITY or any(
        states.get(key) not in _CAPACITY or stage not in readings for stage, _, key in _STAGES
    ):
        return None
    meanings = {**_COMMON, **(SCENES[scene] if scene else _SCENE_DATA["generic"])}
    rows = []
    for stage, label, key in _STAGES:
        relation = readings[stage]
        if relation != "体生用" and relation not in meanings:
            return None
        row = {"stage": stage, "label": label, "relation": relation,
               "otherSeason": states[key]}
        if scene and relation == "体生用":
            row["effort"], row["meaning"], row["condition"] = _effort(scene, effort_role, states["body"], stage)
            rows.append(row)
            continue
        row["meaning"] = meanings[relation]
        if relation == "比和":
            row["harmony"], row["condition"] = _harmony(stage, key, states, readings)
        elif scene and relation == "体克用":
            detail = _control(scene, stage, label, states["body"], states[key])
            row["condition"] = detail.pop("condition")
            row["control"] = detail
        else:
            row["condition"] = _SCENE_DATA["intensity"]["strong" if states[key] in ("旺", "相") else "other"]
        rows.append(row)
    return {"scene": scene, **({"effortRole": effort_role} if effort_role else {}), "bodySeason": states["body"], "rows": rows,
            "scope": _SCENE_DATA["scope"]}
