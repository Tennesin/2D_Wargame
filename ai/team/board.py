"""ai/team/board.py — доска команды: секторы вокруг целей и кого из атакующих цель держит на прицеле."""
import math

from engine import bearing_deg, clamp, shortest_angle_diff
from ..tactics.cover import attention

SEP_MIN_DEG, SEP_MAX_DEG = 35.0, 90.0

class TeamBoard:
    def __init__(self, team):
        self.team = team
        self._slot = {}
        self._focus = {}

    def slot(self, brain):
        return self._slot.get(id(brain))

    def focus(self, target):
        return self._focus.get(id(target))

    def update(self, fleet):
        """Раз в кадр до мозгов: боты команды группируются по своим целям."""
        self._slot, self._focus = {}, {}
        groups = {}
        for b in fleet.bots:
            t = b.target
            if b.tank.alive and b.tank.team is self.team and t is not None and t.alive:
                groups.setdefault(id(t), (t, []))[1].append(b)
        for target, bots in groups.values():
            self._watch(target, bots)
            self._spread(target, bots)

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