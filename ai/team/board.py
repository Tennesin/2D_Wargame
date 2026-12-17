"""ai/team/board.py — доска команды: секторы вокруг целей, ось фронта, передовая, угрозы, общая цель."""
import math

from engine import PX_PER_M, bearing_deg, clamp, shortest_angle_diff
from ..tactics.cover import attention
from .roles import FRONT_ROLES, role_of

SEP_MIN_DEG, SEP_MAX_DEG = 35.0, 90.0
SUPPORT_BACK_M = 6.0         # поддержка стоит не ближе этого к врагу, чем самый передний боец фронта
RALLY_BACK_M = 12.0          # точка сбора: так далеко позади центра фронта
SHARED_HP_M = 15.0           # общая цель: на сколько условных метров «ближе» кажется раненый враг

def _center(tanks):
    if not tanks:
        return None
    n = len(tanks)
    return sum(t.x for t in tanks) / n, sum(t.y for t in tanks) / n

class TeamBoard:
    def __init__(self, team):
        self.team = team
        self.own_center = None       # центр своей стороны (px мира)
        self.foe_center = None
        self.axis = (0.0, 0.0)       # единичный вектор от своих к врагам; (0, 0): расчёта нет
        self.front_depth = None      # глубина самого переднего бойца фронта (None: фронта нет)
        self.rear_depth = None       # глубина самого заднего своего
        self.shared_target = None    # враг, которого бьём вместе
        self._slot = {}
        self._focus = {}
        self._fronts = []
        self._threat = {}

    # ---------- запросы ----------
    def slot(self, brain):
        return self._slot.get(id(brain))

    def focus(self, target):
        return self._focus.get(id(target))

    def threat_of(self, foe):
        """Насколько враг опасен для нас: 0..1 (1: самый опасный из живых)."""
        return self._threat.get(id(foe), 0.0)

    def depth(self, x, y):
        """Положение точки вдоль оси фронта относительно центра своих, px. Плюс: ближе к врагу."""
        if self.own_center is None:
            return 0.0
        return (x - self.own_center[0]) * self.axis[0] + (y - self.own_center[1]) * self.axis[1]

    def support_limit(self, me):
        """Самая передняя глубина, на которую можно выезжать поддержке, или None (ограничения нет:
        других бойцов фронта нет)."""
        others = [t for t in self._fronts if t is not me]
        if not others:
            return None
        return max(self.depth(t.x, t.y) for t in others) - SUPPORT_BACK_M * PX_PER_M

    def rally_point(self, me):
        """Куда отходить к своим: центр фронта, сдвинутый назад. None: фронта нет."""
        others = [t for t in self._fronts if t is not me]
        c = _center(others)
        if c is None:
            return None
        back = RALLY_BACK_M * PX_PER_M
        return c[0] - self.axis[0] * back, c[1] - self.axis[1] * back

    def clamp_behind(self, point, limit):
        """Точка, сдвинутая назад вдоль оси так, чтобы её глубина не превышала limit."""
        over = self.depth(*point) - limit
        if over <= 0.0:
            return point
        return point[0] - self.axis[0] * over, point[1] - self.axis[1] * over

    # ---------- кадр ----------
    def update(self, fleet):
        """Раз в кадр до мозгов."""
        self._slot, self._focus = {}, {}
        mine = fleet.team_vehicles(self.team)
        foes = [t for t in fleet.vehicles if t.alive and t.team is not self.team]
        self._survey(mine, foes)

        groups = {}
        for b in fleet.bots:
            t = b.target
            if b.tank.alive and b.tank.team is self.team and t is not None and t.alive:
                groups.setdefault(id(t), (t, []))[1].append(b)
        for target, bots in groups.values():
            self._watch(target, bots)
            self._spread(target, bots)

    def _survey(self, mine, foes):
        self.own_center, self.foe_center = _center(mine), _center(foes)
        self.axis = (0.0, 0.0)
        if self.own_center is not None and self.foe_center is not None:
            dx = self.foe_center[0] - self.own_center[0]
            dy = self.foe_center[1] - self.own_center[1]
            ln = math.hypot(dx, dy)
            if ln > 1.0:
                self.axis = (dx / ln, dy / ln)

        self._fronts = [t for t in mine if role_of(t) in FRONT_ROLES]
        self.front_depth = max((self.depth(t.x, t.y) for t in self._fronts), default=None)
        self.rear_depth = min((self.depth(t.x, t.y) for t in mine), default=None)

        raw = {id(f): f.spec.dps * (0.5 + 0.5 * f.hp / f.max_hp) for f in foes}
        top = max(raw.values(), default=0.0)
        self._threat = {k: v / top for k, v in raw.items()} if top > 0.0 else {}

        self.shared_target = None
        if self.own_center is not None and foes:
            ox, oy = self.own_center
            self.shared_target = min(
                foes, key=lambda f: math.hypot(f.x - ox, f.y - oy) / PX_PER_M
                                    - SHARED_HP_M * (1.0 - f.hp / f.max_hp))

    # ---------- секторы (без изменений) ----------
    def _watch(self, target, bots):
        tanks = [b.tank for b in bots]
        for tank in tanks:
            if attention(target, tank, tanks) == "me":
                self._focus[id(target)] = tank
                return

    def _spread(self, target, bots):
        """Расходимся веером, сохраняя порядок вокруг цели: пути не пересекаются."""
        n = len(bots)
        if n < 2:
            return
        ang = [bearing_deg(target.x, target.y, b.tank.x, b.tank.y) for b in bots]
        s = sum(math.sin(math.radians(a)) for a in ang)
        c = sum(math.cos(math.radians(a)) for a in ang)
        center = math.degrees(math.atan2(s, c))
        order = sorted(range(n), key=lambda i: shortest_angle_diff(ang[i], center))
        sep = clamp(360.0 / (n + 1), SEP_MIN_DEG, SEP_MAX_DEG)
        for rank, i in enumerate(order):
            self._slot[id(bots[i].brain)] = (center + (rank - (n - 1) / 2.0) * sep) % 360.0