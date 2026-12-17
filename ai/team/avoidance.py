"""ai/team/avoidance.py — локальное избегание техники: объезд и ограничение скорости сближения."""
import math

from engine import PX_PER_M, clamp, heading_vector

LOOK_BASE_M = 10.0        # минимальная дальность «щупа» вперёд
LOOK_PER_MS = 1.2         # плюс метров на каждый м/с собственной скорости
MARGIN_M = 1.5            # запас между корпусами союзников
ENEMY_MARGIN_M = 2.5      # врага объезжаем шире
MAX_DEFLECT_DEG = 55.0    # максимальный увод курса от одной машины
MAX_TOTAL_DEG = 75.0      # и суммарно от всех
HARD_GAP_M = 1.0          # просвет меньше этого: стоим
TOUCH_MS = 0.7            # допустимая скорость сближения вплотную
BRAKE_MS2 = 2.5           # расчётное торможение
SIDE_HOLD_S = 1.5         # сколько секунд помним выбранную сторону объезда
ENEMY_GAP_M = 3.0         # ближе этого просвета к вражескому корпусу не подъезжаем
BRAKE_SAFETY = 0.8        # запас к тормозному пути


def _radius(tank):
    s = tank.spec
    return (s.COLLISION_HALF_W_PX + s.COLLISION_HALF_L_PX) / 2.0


def _extents(tank, dx, dy):
    """Половина корпуса вдоль направления (dx, dy) и поперёк него, px."""
    _, _, half_w, half_l, angle = tank.hull_obb()
    fx, fy = heading_vector(angle)
    c, s = abs(dx * fx + dy * fy), abs(dx * fy - dy * fx)
    return half_l * c + half_w * s, half_w * c + half_l * s


class AllyAvoider:
    """Корректирует (курс, газ) мозга: уводит курс от машины на пути и не даёт подъехать к ней быстро."""

    def __init__(self):
        self._side = {}          # id(машины) -> [сторона объезда (+1 вправо), ttl]

    def adjust(self, dt, me, heading, go, ctx, ignore=None):
        """ignore: враг, которого объезжать не надо (обычно цель: к ней как раз подъезжаем)."""
        if go == 0.0 or me.stunned:
            return heading, go
        for mem in self._side.values():
            mem[1] -= dt
        self._side = {k: m for k, m in self._side.items() if m[1] > 0.0}

        fwd = 1.0 if go > 0.0 else -1.0                 # go < 0: едем задом
        dx, dy = heading_vector(heading)
        dx, dy = dx * fwd, dy * fwd                     # куда реально поедем
        rx, ry = -dy, dx                                # вправо от направления движения
        mvx, mvy = me.velocity_px()
        v_along = (mvx * dx + mvy * dy) / PX_PER_M      # м/с вдоль движения
        look = (LOOK_BASE_M + LOOK_PER_MS * max(0.0, v_along)) * PX_PER_M
        r_me = _radius(me)

        obstacles = [(t, MARGIN_M) for t in ctx.fleet.allies_of(me)]
        obstacles += [(t, ENEMY_MARGIN_M) for t in ctx.fleet.enemies_of(me) if t is not ignore]

        shift, cap_ms, brake = 0.0, float("inf"), False
        for other, margin_m in obstacles:
            px, py = other.x - me.x, other.y - me.y
            reach = r_me + _radius(other) + margin_m * PX_PER_M
            along = px * dx + py * dy
            if along <= 0.0 or along > look + reach:
                continue                                 # позади или далеко
            lateral = px * rx + py * ry
            if abs(lateral) >= reach:
                continue                                 # мимо курса

            # сторона объезда: от машины; лоб в лоб все уходят вправо
            mem = self._side.get(id(other))
            if mem is None:
                side = 1.0 if (abs(lateral) < 0.15 * reach or lateral < 0.0) else -1.0
                mem = self._side[id(other)] = [side, SIDE_HOLD_S]
            mem[1] = SIDE_HOLD_S
            depth = 1.0 - abs(lateral) / reach
            near = 1.0 - clamp(along / (look + reach), 0.0, 1.0)
            shift += mem[0] * MAX_DEFLECT_DEG * depth * (0.3 + 0.7 * near)

            # скорость: сближаемся не быстрее, чем успеем остановиться до HARD_GAP_M
            gap = (math.hypot(px, py) - r_me - _radius(other)) / PX_PER_M
            ovx, ovy = other.velocity_px()
            other_along = (ovx * dx + ovy * dy) / PX_PER_M
            closing = v_along - other_along
            allowed = 0.0 if gap <= HARD_GAP_M else math.sqrt(2.0 * BRAKE_MS2 * (gap - HARD_GAP_M)) + TOUCH_MS
            cap_ms = min(cap_ms, max(0.0, allowed + other_along))
            if closing > allowed * 1.1:
                brake = True

        if shift:
            heading = (heading + clamp(shift, -MAX_TOTAL_DEG, MAX_TOTAL_DEG)) % 360.0
        if brake and v_along > 0.5:
            go = -fwd                                    # противоположный газ = торможение
        elif cap_ms != float("inf"):
            cap_go = cap_ms * 3.6 / max(me.spec.v_max, 1.0)
            go = fwd * min(abs(go), cap_go)
        return heading, go


def approach_limit(me, heading, go, ctx, target=None, keep_px=0.0):
    """Ограничивает газ так, чтобы успеть остановиться перед врагом (и на дистанции keep_px от цели)."""
    if go == 0.0 or me.stunned:
        return go
    fwd = 1.0 if go > 0.0 else -1.0
    dx, dy = heading_vector(heading)
    dx, dy = dx * fwd, dy * fwd
    mx, my, half_w, half_l, _ = me.hull_obb()
    vx, vy = me.velocity_px()
    speed = max(0.0, (vx * dx + vy * dy) / PX_PER_M)
    decel = me.spec.decel_brake / 3.6 * BRAKE_SAFETY

    cap = math.inf
    for foe in ctx.fleet.enemies_of(me):
        fx, fy = foe.hull_obb()[:2]
        px, py = fx - mx, fy - my
        along = px * dx + py * dy
        if along <= 0.0:
            continue
        safe = math.inf
        foe_along, foe_side = _extents(foe, dx, dy)
        if abs(py * dx - px * dy) < half_w + foe_side + 1.0 * PX_PER_M:     # корпус прямо по курсу
            safe = (along - half_l - foe_along) / PX_PER_M - ENEMY_GAP_M
        dist = math.hypot(px, py)
        if foe is target and keep_px > 0.0 and along > 0.5 * dist:
            safe = min(safe, (dist - keep_px) / PX_PER_M)
        if safe != math.inf:
            cap = min(cap, math.sqrt(2.0 * decel * max(0.0, safe)))

    if cap == math.inf:
        return go
    if speed > cap + 0.5:
        return -fwd
    if cap < 0.3:
        return 0.0
    return fwd * min(abs(go), cap * 3.6 / max(me.spec.v_max, 1.0))