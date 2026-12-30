import math
from datetime import date, datetime, timedelta
from decimal import Decimal

def equationOfTime(d: date) -> Decimal:
    """用正午太阳赤经估算均时差，单位为分钟。"""
    # 儒略日数（Fliegel–Van Flandern），再折算到 J2000.0 起算的天数
    a = (14 - d.month) // 12
    y = d.year + 4800 - a
    m = d.month + 12 * a - 3
    jdn = (d.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100
           + y // 400 - 32045)
    n = float(jdn) - 2451545.0

    mean_longitude = (280.460 + 0.9856474 * n) % 360.0          # 平黄经 L
    mean_anomaly = math.radians((357.528 + 0.9856003 * n) % 360.0)  # 平近点角 g
    # 中心差修正 → 真黄经 λ
    ecliptic_longitude = math.radians(
        mean_longitude + 1.915 * math.sin(mean_anomaly)
        + 0.020 * math.sin(2 * mean_anomaly)
    )
    obliquity = math.radians(23.439 - 0.0000004 * n)            # 黄赤交角 ε
    right_ascension = math.degrees(math.atan2(
        math.cos(obliquity) * math.sin(ecliptic_longitude),
        math.cos(ecliptic_longitude),
    )) % 360.0
    # 平太阳与真太阳的赤经差，折到 ±180° 再按 4 分钟/度换算
    delta = (mean_longitude - right_ascension + 180.0) % 360.0 - 180.0
    return Decimal(str(4.0 * delta))

def toTrueSolarTime(local_dt: datetime, longitude: Decimal) -> datetime:
    """北京时间 → 真太阳时。北京时间基准 = 东经 120°；每偏 1° = 4 分钟。"""
    longitude = Decimal(str(longitude))
    longitude_corr = (longitude - Decimal('120')) * Decimal('4')
    eot = equationOfTime(local_dt.date())
    return local_dt + timedelta(minutes=float(longitude_corr + eot))
