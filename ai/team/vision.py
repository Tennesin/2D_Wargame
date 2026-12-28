"""ai/team/vision.py — командное знание о противнике: кого команда видит сейчас, где видела в последний раз,
какие веера обзора у живых союзников."""
import math
import time
from typing import NamedTuple, Optional

from engine import PX_PER_M, QUALITY
from world.vision import blockers_near, can_see, build_fan, blocker_points

SPOT_INTERVAL_S = 0.10        # как часто пересчитываем, кого видим
LOSE_DELAY_S = 0.30           # цель, потерянная из виду, ещё столько «держится» (против мерцания на краю)
BLOCKER_MARGIN_PX = 100.0
FAN_MOVE_PX = 1.0 * PX_PER_M  # веер пересчитывается, когда наблюдатель сдвинулся больше
FANS_PER_TICK = 3             # сколько «устаревших» вееров пересчитываем за тик (новые считаются всегда)
SIGHTING_MEMORY_S = 45.0      # как долго помним, где видели врага
EXTRAPOLATE_MAX_S = 6.0       # насколько вперёд по скорости продолжаем его путь в search_point
KNOWN_GRACE_S = 1.5           # потерянный из виду враг остаётся «известным» ещё столько секунд
AWARE_M = 10.0                # враг ближе этого известен всегда (корпус рядом чувствуется и сквозь стену)
RENDER_MOVE_PX = 0.10 * PX_PER_M   # наблюдатель сдвинулся больше: веер для рисунка строится заново
RENDER_FAN_BUDGET_S = 0.005        # сколько секунд за кадр можно тратить на такие пересчёты
RENDER_REVEAL_PX = 120.0           # на сколько px луч заходит за камень: видимая часть камня
DEATH_VIEW_S = 3.0                 # сколько секунд держится обзор погибшей машины

class Sighting:
    """Последнее наблюдение врага."""
    __slots__ = ("tank", "x", "y", "vx", "vy", "hp", "time")

    def __init__(self, tank, x, y, vx, vy, hp, time):
        self.tank, self.x, self.y, self.vx, self.vy, self.hp, self.time = tank, x, y, vx, vy, hp, time

class _Echo(NamedTuple):
    """Посмертный обзор: то, что машина видела в момент гибели."""
    until: float                   # время доски, когда обзор погаснет
    x: float
    y: float
    r: float
    blockers: list
    fan: Optional[object]          # веер для рисунка (только у доски игрока)

class VisionBoard:
    def __init__(self, team, terrain, walls, explored=None, interval=SPOT_INTERVAL_S):
        """explored не None: доска строит веера обзора союзников и пополняет память разведанного."""
        self.team = team
        self.terrain = terrain
        self.walls = walls
        self.explored = explored
        self.interval = interval
        self.clock = 0.0
        self.last_contact = -1e9     # когда команда в последний раз хоть кого-то видела
        self.observers = []
        self.fans = []
        self._fan_obs = []
        self._draw_cache = {}
        self.last_seen = {}
        self._visible = {}
        self._acc = interval
        self._fan_cache = {}
        self._world_sig = None
        self.echoes = []
        self._had_observers = False

    @property
    def active(self):
        """Были ли у команды наблюдатели (после гибели всех туман не выключается)."""
        return self._had_observers

    # ---------- кадр ----------

    def _catch_deaths(self):
        """Превращает обзор только что погибших машин в посмертный."""
        dead = [t for t in self.observers if not t.alive]
        if not dead:
            return
        self.observers = [t for t in self.observers if t.alive]
        self._fan_obs = [(fan, obs) for fan, obs in self._fan_obs if obs.alive]
        self.fans = [fan for fan, _ in self._fan_obs]

        for tank in dead:
            x, y = tank.hull_obb()[:2]
            r = tank.vision_px
            blockers = blockers_near(self.walls, x, y, r + BLOCKER_MARGIN_PX)
            fan = None
            if self.explored is not None:
                fan = build_fan(blockers, x, y, r, reveal_px=RENDER_REVEAL_PX)
                extra = [] if QUALITY.fog_partial_rocks else [blocker_points(o) for o in fan.seen]
                self.explored.reveal(fan.points, extra)
            self.echoes.append(_Echo(self.clock + DEATH_VIEW_S, x, y, r, blockers, fan))

    def update(self, dt, fleet):
        self.clock += dt
        self._catch_deaths()
        self.echoes = [e for e in self.echoes if e.until > self.clock]
        self._acc += dt
        if self._acc < self.interval:
            return
        self._acc = 0.0
        mine = fleet.team_vehicles(self.team)
        foes = [t for t in fleet.vehicles if t.alive and t.team is not self.team]
        self.observers = mine
        if mine:
            self._had_observers = True
        views = []
        for obs in mine:
            ox, oy = obs.hull_obb()[:2]
            r = obs.vision_px
            views.append((obs, ox, oy, r, blockers_near(self.walls, ox, oy, r + BLOCKER_MARGIN_PX)))
        ghosts = [(None, e.x, e.y, e.r, e.blockers) for e in self.echoes]
        self._spot(foes, views + ghosts)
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
                    self.last_contact = self.clock
                    break
        for table in (self.last_seen, self._visible):
            for key in [k for k in table if k not in alive]:
                del table[key]
        old = self.clock - SIGHTING_MEMORY_S
        for key in [k for k, s in self.last_seen.items() if s.time < old]:
            del self.last_seen[key]

    def _update_fans(self, views):
        sig = len(self.walls.items)
        self._world_sig = sig
        live, stale = {}, []
        for obs, ox, oy, r, bl in views:
            key = id(obs)
            entry = self._fan_cache.get(key)
            if entry is None:
                stale.append((math.inf, key, ox, oy, r, bl, obs))
                continue
            live[key] = entry
            moved = (ox - entry[1]) ** 2 + (oy - entry[2]) ** 2
            if entry[3] != sig:
                stale.append((1e12 + moved, key, ox, oy, r, bl, obs))
            elif moved > FAN_MOVE_PX ** 2:
                stale.append((moved, key, ox, oy, r, bl, obs))
        stale.sort(key=lambda s: -s[0])
        budget = FANS_PER_TICK
        for score, key, ox, oy, r, bl, obs in stale:
            if score != math.inf:
                if budget <= 0:
                    break
                budget -= 1
            fan = build_fan(bl, ox, oy, r)
            live[key] = (fan, ox, oy, sig, obs)
            if not QUALITY.fog_glide:
                extra = [] if QUALITY.fog_partial_rocks else [blocker_points(o) for o in fan.seen]
                self.explored.reveal(fan.points, extra)
        self._fan_cache = live
        self.fans = [e[0] for e in live.values()]
        self._fan_obs = [(e[0], e[4]) for e in live.values()]

    def live_fans(self, glide=False, zone=None):
        """Веера для РИСОВАНИЯ: [(веер, dx, dy)]."""
        self._catch_deaths()
        if glide:
            out = self._render_fans(zone)
        else:
            out = [(fan, 0.0, 0.0) for fan, _ in self._fan_obs]
        out += [(e.fan, 0.0, 0.0) for e in self.echoes if e.fan is not None]
        return out

    def _render_fans(self, zone=None):
        sig = len(self.walls.items)
        cache = self._draw_cache
        jobs, fresh = [], {}
        for obs in self.observers:
            if not obs.alive:
                continue
            ox, oy = obs.hull_obb()[:2]
            e = cache.get(id(obs))
            if e is None:
                jobs.append((math.inf, obs, ox, oy, None))
                continue
            step = RENDER_MOVE_PX
            if zone is not None:
                x0, y0, x1, y1 = zone
                r = obs.vision_px
                if ox + r < x0 or ox - r > x1 or oy + r < y0 or oy - r > y1:
                    step = FAN_MOVE_PX      # обзор вне зоны: хватает точности памяти разведанного
            moved = (ox - e[1]) ** 2 + (oy - e[2]) ** 2
            if e[3] != sig:
                jobs.append((1e12 + moved, obs, ox, oy, e))
            elif moved > step ** 2:
                jobs.append((moved, obs, ox, oy, e))
            else:
                fresh[id(obs)] = e

        jobs.sort(key=lambda j: -j[0])                    # сначала те, кто сильнее всего сдвинулся
        deadline = time.perf_counter() + RENDER_FAN_BUDGET_S
        for i, (_, obs, ox, oy, old) in enumerate(jobs):
            if old is not None and i > 0 and time.perf_counter() >= deadline:
                fresh[id(obs)] = old                      # не успели: рисуем прежний веер со сдвигом
                continue
            r = obs.vision_px
            bl = blockers_near(self.walls, ox, oy, r + BLOCKER_MARGIN_PX)
            fan = build_fan(bl, ox, oy, r, reveal_px=RENDER_REVEAL_PX)
            rx, ry = (ox, oy) if old is None else (old[5], old[6])
            if self.explored is not None and (
                    old is None or old[3] != sig or (ox - rx) ** 2 + (oy - ry) ** 2 > FAN_MOVE_PX ** 2):
                extra = [] if QUALITY.fog_partial_rocks else [blocker_points(o) for o in fan.seen]
                self.explored.reveal(fan.points, extra)
                rx, ry = ox, oy
            fresh[id(obs)] = [fan, ox, oy, sig, obs, rx, ry]

        self._draw_cache = fresh
        out = []
        for e in fresh.values():
            fan, obs = e[0], e[4]
            ox, oy = obs.hull_obb()[:2]
            out.append((fan, ox - fan.x, oy - fan.y))     # у свежего веера смещение почти ноль
        return out

    # ---------- запросы ----------
    def is_visible(self, tank):
        """Видит ли команда эту технику сейчас (своих: всегда)."""
        if tank.team is self.team:
            return True
        t = self._visible.get(id(tank))
        return t is not None and self.clock - t <= LOSE_DELAY_S

    def is_known(self, tank, grace=KNOWN_GRACE_S):
        """Известен ли враг команде: виден сейчас или был виден не дольше grace секунд назад."""
        if tank.team is self.team:
            return True
        t = self._visible.get(id(tank))
        return t is not None and self.clock - t <= grace

    def known_enemies(self, fleet, grace=KNOWN_GRACE_S):
        return [t for t in fleet.vehicles
                if t.alive and t.team is not self.team and self.is_known(t, grace)]

    def known_points(self, fleet, grace=KNOWN_GRACE_S):
        """Где, по мнению команды, враги: известные в настоящем положении, остальные в последнем виденном."""
        out = []
        for foe in fleet.vehicles:
            if not foe.alive or foe.team is self.team:
                continue
            if self.is_known(foe, grace):
                out.append((foe.x, foe.y))
                continue
            s = self.last_seen.get(id(foe))
            if s is not None:
                out.append((s.x, s.y))
        return out

    def sees_point(self, x, y):
        """Лежит ли точка в обзоре живого союзника или в посмертном обзоре."""
        if any(fan.contains(x, y) for fan in self.fans):
            return True
        return any(e.fan is not None and e.fan.contains(x, y) for e in self.echoes)

    def visible_enemies(self, fleet):
        return [t for t in fleet.vehicles
                if t.alive and t.team is not self.team and self.is_visible(t)]

    def sighting(self, tank):
        return self.last_seen.get(id(tank))

    def _extrapolate(self, s):
        age = min(self.clock - s.time, EXTRAPOLATE_MAX_S)
        return s.x + s.vx * age, s.y + s.vy * age

    def search_point(self, near=None):
        """Куда ехать искать: последняя известная позиция потерянного врага, продолженная по его скорости."""
        best, best_key = None, None
        for s in self.last_seen.values():
            if self.is_visible(s.tank):
                continue
            key = (self.clock - s.time) if near is None else math.hypot(s.x - near[0], s.y - near[1])
            if best_key is None or key < best_key:
                best, best_key = s, key
        return None if best is None else self._extrapolate(best)

    def forget_near(self, x, y, radius):
        """Бот приехал в точку и никого не нашёл: наблюдения рядом с ней больше не гонят туда ботов."""
        r2 = radius * radius
        for key, s in list(self.last_seen.items()):
            ex, ey = self._extrapolate(s)
            if (s.x - x) ** 2 + (s.y - y) ** 2 <= r2 or (ex - x) ** 2 + (ey - y) ** 2 <= r2:
                del self.last_seen[key]

class FoggedFleet:
    """Флот глазами одной команды. Всё, кроме списка врагов, берётся у настоящего Fleet."""

    def __init__(self, fleet, board, active):
        self._fleet = fleet
        self._board = board
        self._active = active            # функция() -> bool: туман для ботов включён

    def __getattr__(self, name):
        return getattr(self._fleet, name)

    def enemies_of(self, v):
        real = self._fleet.enemies_of(v)
        if not self._active():
            return real
        board = self._board
        near2 = (AWARE_M * PX_PER_M) ** 2
        return [t for t in real
                if board.is_known(t) or (t.x - v.x) ** 2 + (t.y - v.y) ** 2 <= near2]