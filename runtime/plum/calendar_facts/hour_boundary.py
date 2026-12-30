from typing import Any, Dict

from .common import BRANCHES, HOUR, wall_us

HOUR_BOUNDARY_DISCLOSURE_SECONDS = 300


def hour_window_offsets(wall):
    since = (wall + HOUR) % (2 * HOUR)
    return since, 2 * HOUR - since


def within_hour_boundary(distance_us):
    return distance_us <= HOUR_BOUNDARY_DISCLOSURE_SECONDS * 1_000_000


def hour_boundary_proximity(precision: str, true_solar_dt, *, clock_label: str = "真太阳时") -> Dict[str, Any]:
    """Seconds from the nearest true-solar double-hour boundary."""
    if str(precision) == "unknown" or true_solar_dt is None:
        return {}
    wall = wall_us(true_solar_dt)
    to_start, to_end = hour_window_offsets(wall)
    index = ((wall + HOUR) // (2 * HOUR)) % 12
    if to_start <= to_end:
        distance, adjacent_index, side = to_start, (index - 1) % 12, "after_start"
    else:
        distance, adjacent_index, side = to_end, (index + 1) % 12, "before_end"
    margin = distance // 1_000_000
    if not within_hour_boundary(distance):
        return {"near_hour_boundary": False,
                "disclosure_threshold_seconds": HOUR_BOUNDARY_DISCLOSURE_SECONDS,
                "boundary_margin_seconds": int(margin)}
    boundary = wall - to_start if side == "after_start" else wall + to_end
    boundary_seconds = (boundary // 1_000_000) % 86400
    return {
        "near_hour_boundary": True,
        "disclosure_threshold_seconds": HOUR_BOUNDARY_DISCLOSURE_SECONDS,
        "boundary_margin_seconds": int(margin),
        "boundary_side": side,
        "boundary_clock": (
            f"{boundary_seconds // 3600:02d}:"
            f"{(boundary_seconds % 3600) // 60:02d}"
        ),
        "current_hour_branch": BRANCHES[index],
        "adjacent_hour_branch": BRANCHES[adjacent_index],
        "affected_surfaces": [
            "时柱十神", "时柱神煞", "子女宫", "晚年运", "命宫", "身宫", "小运",
        ],
        "disclosure_required": True,
        "basis": (
            f"{clock_label}距{BRANCHES[adjacent_index]}时边界仅 {int(margin)} 秒；"
            "时柱及其派生面必须按相邻候选条件化。"
        ),
    }
