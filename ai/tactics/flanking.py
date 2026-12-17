"""ai/tactics/flanking.py — обход вражеского строя по краю и кружение вокруг жертвы."""
import math

from engine import PX_PER_M, WORLD, bearing_deg, heading_vector, shortest_angle_diff, clamp
from vehicles.chassis.params import KMH_TO_PX
from ..team.roles import BACK_ROLES, role_of
from .gunnery import outflank_feasibility

# --- обход строя ---
CORRIDOR_M = 18.0            # враг ближе этого к прямой до цели: идём в обход
CORRIDOR_EXIT_K = 1.25       # гистерезис: чтобы не метаться на границе
WING_M = 22.0                # насколько шире крайнего врага проходит маршрут
WING_TOL_M = 6.0
PASS_M = 10.0                # насколько глубже строя заезжаем, прежде чем свернуть
WORLD_MARGIN_M = 12.0

# --- кружение ---
ORBIT_GAP_M = 7.0            # просвет между корпусами на орбите
ORBIT_MAX_M = 24.0
ORBIT_ENTER_K = 2.0          # начинаем кружить, если ближе radius * это
ORBIT_ENTER_MIN_M = 30.0
ORBIT_FEASIBLE_ENTER = 0.95  # враг не успевает доворачиваться
ORBIT_FEASIBLE_STAY = 0.82
ORBIT_CORR_DEG = 55.0        # насколько курс доворачивается к орбите или от неё
ORBIT_PROBE_DEG = (20.0, 40.0)
FLIP_PAUSE_S = 1.5


def _segment_dist(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    ln = abx * abx + aby * aby
    t = 0.0 if ln < 1e-9 else clamp(((px - ax) * abx + (py - ay) * aby) / ln, 0.0, 1.0)
    return math.hypot(ax + abx * t - px, ay + aby * t - py)


class FlankPlanner:
    def __init__(self, rng):
        self.side = rng.choice((-1, 1))       # крыло для обхода
        self.direction = self.side            # направление кружения
        self._detour = False
        self._flip_in = 0.0

    def tick(self, dt):
        if self._flip_in > 0.0:
            self._flip_in -= dt

    def reset(self):
        self._detour = False

    # ---------- обход строя ----------
    def wing_point(self, me, enemy, ctx):
        """Путевая точка в обход строя или None, если к цели можно ехать напрямую."""
        limit = CORRIDOR_M * PX_PER_M * (CORRIDOR_EXIT_K if self._detour else 1.0)
        near_line = []
        for foe in ctx.fleet.enemies_of(me):
            if foe is enemy or role_of(foe) in BACK_ROLES:
                continue
            d = _segment_dist(foe.x, foe.y, me.x, me.y, enemy.x, enemy.y)
            if d < 2.0 * limit:
                near_line.append((foe, d))
        if not any(d < limit for _, d in near_line):
            self._detour = False
            return None

        board = ctx.board
        if board is not None and board.axis != (0.0, 0.0):
            ax, ay = board.axis
        else:
            ln = math.hypot(enemy.x - me.x, enemy.y - me.y) or 1.0
            ax, ay = (enemy.x - me.x) / ln, (enemy.y - me.y) / ln
        lx, ly = -ay, ax

        def along(t):
            return (t.x - enemy.x) * ax + (t.y - enemy.y) * ay

        def lat(t):
            return (t.x - enemy.x) * lx + (t.y - enemy.y) * ly

        blockers = [f for f, _ in near_line]
        near = min(along(f) for f in blockers)
        far = max(along(f) for f in blockers)
        if along(me) >= far:                              # строй уже позади
            self._detour = False
            return None

        wing = WING_M * PX_PER_M
        if not self._detour:                              # крыло выбираем один раз: что ближе
            self.side = min((1, -1), key=lambda s: abs(
                s * (max(s * lat(f) for f in blockers) + wing) - lat(me)))
        self._detour = True

        def point(side):
            edge = max(side * lat(f) for f in blockers) + wing
            if side * lat(me) < edge - WING_TOL_M * PX_PER_M:
                depth = max(along(me), near - wing)       # сначала выходим на край
            else:
                depth = far + PASS_M * PX_PER_M           # потом идём в тыл
            return (enemy.x + ax * depth + lx * side * edge,
                    enemy.y + ay * depth + ly * side * edge)

        hw = WORLD.half_w_px - WORLD_MARGIN_M * PX_PER_M
        hh = WORLD.half_h_px - WORLD_MARGIN_M * PX_PER_M
        x, y = point(self.side)
        if abs(x) > hw or abs(y) > hh:                    # крыло упёрлось в край карты
            x, y = point(-self.side)
            if abs(x) <= hw and abs(y) <= hh:
                self.side = -self.side
        return clamp(x, -hw, hw), clamp(y, -hh, hh)

    # ---------- кружение ----------
    @staticmethod
    def orbit_radius(me, enemy):
        """Безопасный радиус: не задеть корпус и успевать поворачивать."""
        safe = (me.spec.COLLISION_HALF_L_PX + enemy.spec.COLLISION_HALF_L_PX
                + ORBIT_GAP_M * PX_PER_M)
        turn = math.radians(max(me.spec.hull_turn * 0.7, 1.0))
        return min(max(safe, me.spec.v_avg * KMH_TO_PX / turn), ORBIT_MAX_M * PX_PER_M)

    def can_orbit(self, me, enemy, dist, orbiting):
        """Кружить можно только с круговой башней и если враг не успевает за нами."""
        if me.spec.TURRET_ARC_DEG < 360.0 or me.tracks.broken:
            return False
        radius = self.orbit_radius(me, enemy)
        reach = max(radius * ORBIT_ENTER_K, ORBIT_ENTER_MIN_M * PX_PER_M)
        need = ORBIT_FEASIBLE_ENTER
        if orbiting:
            reach *= 1.4
            need = ORBIT_FEASIBLE_STAY
        return dist <= reach and outflank_feasibility(me, enemy, radius) >= need

    def start(self, me, enemy):
        """Крутимся в ту сторону, с которой ближе до кормы."""
        theta = bearing_deg(enemy.x, enemy.y, me.x, me.y)
        self.direction = 1 if shortest_angle_diff(enemy.hull_angle + 180.0, theta) >= 0.0 else -1

    def step(self, me, enemy, ctx, radius):
        """Курс корпуса на этом шаге или None, если орбита перекрыта с обеих сторон."""
        if self._blocked(me, enemy, ctx, radius, self.direction):
            if self._flip_in > 0.0 or self._blocked(me, enemy, ctx, radius, -self.direction):
                return None
            self.direction = -self.direction
            self._flip_in = FLIP_PAUSE_S
        dist = math.hypot(enemy.x - me.x, enemy.y - me.y)
        err = clamp((dist - radius) / (radius * 0.5), -1.0, 1.0)   # >0: мы дальше орбиты
        to_enemy = bearing_deg(me.x, me.y, enemy.x, enemy.y)
        return (to_enemy - self.direction * (90.0 - err * ORBIT_CORR_DEG)) % 360.0

    @staticmethod
    def _blocked(me, enemy, ctx, radius, direction):
        theta = bearing_deg(enemy.x, enemy.y, me.x, me.y)
        others = [t for t in ctx.fleet.allies_of(me) + ctx.fleet.enemies_of(me) if t is not enemy]
        for step in ORBIT_PROBE_DEG:
            ang = theta + direction * step
            hx, hy = heading_vector(ang)
            x, y = enemy.x + hx * radius, enemy.y + hy * radius
            hull = me.footprint_at(x, y, (ang + direction * 90.0) % 360.0)[0]
            if ctx.terrain.blocks_obb(hull) or ctx.walls.blocks_obb(hull):
                return True
            if any(t.hits_obb(hull) for t in others):
                return True
        return False