"""ai/team/threat.py — насколько опасна точка: дальность врагов, линия огня, урон, прикрытие."""
import math

from engine import VehicleKind, clamp
from ..tactics.cover import shield_between

FALLOFF = 0.3                # угроза полная до (1 - FALLOFF) дальности врага и спадает к нулю на дальности
SPG_WEIGHT = 0.6             # фугасы САУ неточны: вес меньше
ROCK_SHIELD_K = 0.1          # точка закрыта от врага камнем или стеной
ALLY_SHIELD_K = 0.15         # на линии огня врага стоит мой союзник (его снаряд попадёт в союзника)
DANGER_CAP = 3.0             # потолок в «моих DPS»

def reach_px(foe):
    """Как далеко враг может достать."""
    s = foe.spec
    return s.RANGE_MAX_PX if foe.kind is VehicleKind.SPG else s.SHELL_RANGE_PX

def shield_factor(ctx, me, foe, x, y):
    """Во сколько раз укрытие ослабляет огонь врага по точке (x, y). Навесной огонь САУ не закрывается."""
    if foe.kind is VehicleKind.SPG:
        return 1.0
    if shield_between(ctx, foe, x, y) is not None:
        return ROCK_SHIELD_K
    for ally in ctx.fleet.allies_of(me):
        if ally.raycast(foe.x, foe.y, x, y) is not None:
            return ALLY_SHIELD_K
    return 1.0

def danger_at(ctx, me, x, y, foes):
    """Угроза точке (x, y) в единицах DPS самого бота (0..DANGER_CAP).
    Вражеский снаряд попадает в ближайшего из моей команды, поэтому союзник на линии огня прикрывает точку."""
    total = 0.0
    for foe in foes:
        r = reach_px(foe)
        d = math.hypot(x - foe.x, y - foe.y)
        if d >= r:
            continue
        spg = foe.kind is VehicleKind.SPG
        if spg and d < foe.spec.RANGE_MIN_PX:
            continue                                  # в мёртвой зоне САУ
        w = clamp((r - d) / (FALLOFF * r), 0.0, 1.0)
        k = SPG_WEIGHT if spg else shield_factor(ctx, me, foe, x, y)
        total += foe.spec.dps * w * k
    return min(DANGER_CAP, total / max(me.spec.dps, 1.0))