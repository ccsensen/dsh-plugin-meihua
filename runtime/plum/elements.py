ELEMENT_GENERATES = {'木': '火', '火': '土', '土': '金', '金': '水', '水': '木'}

ELEMENT_CONTROLS = {'木': '土', '火': '金', '土': '水', '金': '木', '水': '火'}

BRANCHES = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥']

BRANCH_ELEMENT = {
    '子': '水', '丑': '土', '寅': '木', '卯': '木', '辰': '土', '巳': '火',
    '午': '火', '未': '土', '申': '金', '酉': '金', '戌': '土', '亥': '水',
}

TRIGRAM_ELEMENTS = {"乾": "金", "兑": "金", "离": "火", "震": "木", "巽": "木", "坎": "水", "艮": "土", "坤": "土"}

SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}

KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

def element_relation(body, other):
    if body == other:
        return "比和"
    if SHENG[other] == body:
        return "用生体"
    if SHENG[body] == other:
        return "体生用"
    if KE[body] == other:
        return "体克用"
    return "用克体"
