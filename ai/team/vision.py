"""ai/team/vision.py — командное знание о противнике: кого команда видит сейчас, где видела в последний раз,
какие веера обзора у живых союзников. Раз в SPOT_INTERVAL_S; в логику ботов подключается на этапе 4."""
import math

from engine import PX_PER_M
from world.vision import blockers_near, can_see, build_fan

SPOT_INTERVAL_S = 0.10        # как часто пересчитываем, кого видим
LOSE_DELAY_S = 0.30           # цель, потерянная из виду, ещё столько «держится» (против мерцания на краю)
BLOCKER_MARGIN_PX = 100.0
FAN_MOVE_PX = 1.0 * PX_PER_M  # веер пересчитывается, когда наблюдатель сдвинулся больше
FANS_PER_TICK = 3             # сколько «устаревших» вееров пересчитываем за тик (новые считаются всегда)
SIGHTING_MEMORY_S = 45.0      # как долго помним, где видели врага
EXTRAPOLATE_MAX_S = 6.0       # насколько вперёд по скорости продолжаем его путь в search_point

class Sighting:
    """Последнее наблюдение врага."""
    __slots__ = ("tank", "x", "y", "vx", "vy", "hp", "time")

    def __init__(self, tank, x, y, vx, vy, hp, time):
        self.tank, self.x, self.y, self.vx, self.vy, self.hp, self.time = tank, x, y, vx, vy, hp, time

class VisionBoard:
    def __init__(self, team, terrain, walls, explored=None, interval=SPOT_INTERVAL_S):
        """explored не None: доска строит веера обзора союзников и пополняет память разведанного."""
        self.team = team
        self.terrain = terrain
        self.walls = walls
        self.explored = explored
        self.interval = interval
        self.clock = 0.0
        self.observers = []          # живые машины команды на последнем тике
        self.fans = []               # ViewFan живых наблюдателей
        self.last_seen = {}          # id(враг) -> Sighting
        self._visible = {}           # id(враг) -> момент последнего обнаружения
        self._acc = interval         # первый тик считаем сразу
        self._fan_cache = {}         # id(наблюдатель) -> (fan, x, y, подпись мира)
        self._world_sig = None
        self._rock_ver = 0
        terrain.rocks.add_move_listener(self._on_rock_moved)

    def _on_rock_moved(self, x, y, r):
        self._rock_ver += 1

    @property
    def active(self):
        """Есть ли у команды хоть один живой наблюдатель."""
        return bool(self.observers)

    # ---------- кадр ----------
    def update(self, dt, fleet):
        self.clock += dt
        self._acc += dt
        if self._acc < self.interval:
            return
        self._acc = 0.0
        mine = fleet.team_vehicles(self.team)
        foes = [t for t in fleet.vehicles if t.alive and t.team is not self.team]
        self.observers = mine
        views = []
        for obs in mine:
            ox, oy = obs.hull_obb()[:2]
            r = obs.vision_px
            views.append((obs, ox, oy, r, blockers_near(self.terrain, self.walls, ox, oy, r + BLOCKER_MARGIN_PX)))
        self._spot(foes, views)
        if self.explored is not None:
            self._update_fans(views)

    def _spot(self, foes, views):
        alive = set()
        for foe in foes:
            key = id(foe)
            alive.add(key)
            for _, ox, oy, r, bl in views:
                if can_see(bl, ox, oy, r, foe):
                    vx, vy = foe.velocity_px()
                    self.last_seen[key] = Sighting(foe, foe.x, foe.y, vx, vy, foe.hp, self.clock)
                    self._visible[key] = self.clock
                    break
        for table in (self.last_seen, self._visible):
            for key in [k for k in table if k not in alive]:
                del table[key]                                   # погибших забываем
        old = self.clock - SIGHTING_MEMORY_S
        for key in [k for k, s in self.last_seen.items() if s.time < old]:
            del self.last_seen[key]

    def _update_fans(self, views):
        sig = (len(self.walls.items), self._rock_ver)            # изменилась ли преграда (стена рухнула, камень сдвинут)
        self._world_sig = sig
        live, stale = {}, []
        for obs, ox, oy, r, bl in views:
            key = id(obs)
            entry = self._fan_cache.get(key)
            if entry is None:
                stale.append((math.inf, key, ox, oy, r, bl))
                continue
            live[key] = entry
            moved = (ox - entry[1]) ** 2 + (oy - entry[2]) ** 2
            if entry[3] != sig:
                stale.append((1e12 + moved, key, ox, oy, r, bl))
            elif moved > FAN_MOVE_PX ** 2:
                stale.append((moved, key, ox, oy, r, bl))
        stale.sort(key=lambda s: -s[0])
        budget = FANS_PER_TICK
        for score, key, ox, oy, r, bl in stale:
            if score != math.inf:
                if budget <= 0:
                    break
                budget -= 1
            fan = build_fan(bl, ox, oy, r)
            live[key] = (fan, ox, oy, sig)
            self.explored.reveal(fan.points)
        self._fan_cache = live
        self.fans = [e[0] for e in live.values()]

    # ---------- запросы ----------
    def is_visible(self, tank):
        """Видит ли команда эту технику сейчас (своих: всегда)."""
        if tank.team is self.team:
            return True
        t = self._visible.get(id(tank))
        return t is not None and self.clock - t <= LOSE_DELAY_S

    def sees_point(self, x, y):
        """Лежит ли точка в обзоре хоть одного живого союзника (нужны веера)."""
        return any(fan.contains(x, y) for fan in self.fans)

    def visible_enemies(self, fleet):
        return [t for t in fleet.vehicles
                if t.alive and t.team is not self.team and self.is_visible(t)]

    def sighting(self, tank):
        return self.last_seen.get(id(tank))

    def search_point(self, near=None):
        """Куда ехать искать: последняя известная позиция потерянного врага, продолженная по его скорости."""
        best, best_key = None, None
        for s in self.last_seen.values():
            if self.is_visible(s.tank):
                continue
            key = (self.clock - s.time) if near is None else math.hypot(s.x - near[0], s.y - near[1])
            if best_key is None or key < best_key:
                best, best_key = s, key
        if best is None:
            return None
        age = min(self.clock - best.time, EXTRAPOLATE_MAX_S)
        return best.x + best.vx * age, best.y + best.vy * age