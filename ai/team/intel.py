"""ai/team/intel.py — куда команде ехать искать противника, пока его никто не видит."""
import math

from engine import PX_PER_M, WORLD, TAU, clamp, VehicleKind
from .roles import Role

# --- слух ---
HEAR_M = 120.0                # дальше этого шум не слышен (0: слуха нет)
HEAR_MIN_KMH = 3.0            # медленнее стоящая машина не слышна
HEAR_SHOT_S = 4.0             # выстрел слышен, даже если машина стоит
HEAR_ERR_K = 0.20             # ошибка оценки: доля расстояния
HEAR_ERR_MIN_M = 8.0          # плюс столько метров
HEAR_REFRESH_S = 3.0          # оценка стоит на месте столько секунд, потом бросается заново
# --- зона интереса ---
HINT_ERR_MIN_M = 25.0         # ошибка подсказки сразу после контакта
HINT_ERR_MAX_M = 90.0
HINT_ERR_GROW_MS = 1.5        # на сколько метров в секунду растёт ошибка без контакта
ZONE_CACHE_S = 6.0            # подсказка пересчитывается раз в столько секунд
# --- осмотр и обход ---
CHECKED_M = 28.0              # радиус осмотренного места
CHECKED_TTL_S = 40.0
ARRIVE_M = 7.0                # бот приехал в точку
SPREAD_M = 9.0                # разнос ботов вокруг общей точки
SWEEP_TRIES = 14
SWEEP_MARGIN_M = 25.0
SWEEP_ASSIGN_GAP_M = 45.0     # точки обхода разных ботов не ближе этого
INSIDE_MARGIN_M = 12.0
# --- время жизни точки у бота ---
TTL_SEEN_S = 10.0
TTL_ZONE_S = 8.0
TTL_SWEEP_S = 15.0
TTL_ARTY_S = 12.0
# --- засечка артиллерии по траектории ---
ARTY_MEMORY_S = 45.0          # сколько помним место выстрела
ARTY_ERR_DEG = 5.0            # ошибка направления, ± градусы
ARTY_ERR_DIST_K = 0.15        # ошибка дальности, ± доля
ARTY_MERGE_M = 30.0           # повторный выстрел ближе этого уточняет прежнюю оценку

class Intel:
    def __init__(self, team, board, fleet, terrain, rng, hint=None):
        """board: VisionBoard команды; hint: функция() -> (x, y) или None (подсказка режима)."""
        self.team = team
        self.board = board
        self.fleet = fleet
        self.terrain = terrain
        self.rng = rng
        self.hint = hint
        self._checked = []        # [[x, y, ttl]]
        self._sound = {}          # id(враг) -> [x, y, ttl]
        self._zone = None         # [x, y, ttl]
        self._targets = {}        # id(бот) -> [x, y, ttl, источник]
        self._arty = {}           # id(САУ) -> [x, y, ttl]
        self._seen_shells = set() # снаряды, по которым засечка уже сделана
        self._arty_stamp = 0      # растёт с каждой новой засечкой

    def tick(self, dt):
        for item in self._checked:
            item[2] -= dt
        self._checked = [c for c in self._checked if c[2] > 0.0]
        for table in (self._sound, self._targets, self._arty):
            for key in [k for k, v in table.items() if v[2] - dt <= 0.0]:
                del table[key]
            for v in table.values():
                v[2] -= dt
        if self._zone is not None:
            self._zone[2] -= dt
            if self._zone[2] <= 0.0:
                self._zone = None

    # ---------- артиллерия ----------
    def watch_artillery(self, shells):
        """Засекает новые вражеские снаряды и по траектории оценивает, где стоит САУ."""
        self._seen_shells &= set(shells)                 # упавшие снаряды забываем
        for shell in shells:
            if shell in self._seen_shells:
                continue
            self._seen_shells.add(shell)
            owner = shell.owner
            if owner is None or owner.team is self.team:
                continue
            dx, dy = shell.sx - shell.tx, shell.sy - shell.ty      # от точки падения назад к орудию
            a = math.atan2(dy, dx) + math.radians(self.rng.uniform(-ARTY_ERR_DEG, ARTY_ERR_DEG))
            d = math.hypot(dx, dy) * self.rng.uniform(1.0 - ARTY_ERR_DIST_K, 1.0 + ARTY_ERR_DIST_K)
            x, y = shell.tx + math.cos(a) * d, shell.ty + math.sin(a) * d
            old = self._arty.get(id(owner))
            if old is not None and math.hypot(x - old[0], y - old[1]) < ARTY_MERGE_M * PX_PER_M:
                x, y = (x + old[0]) / 2.0, (y + old[1]) / 2.0
            x, y = self._inside(x, y)
            self._arty[id(owner)] = [x, y, ARTY_MEMORY_S]
            self._arty_stamp += 1

    def _hunts_arty(self, bot):
        """Разведчик ищет арту всегда, остальные только когда у врага не осталось ничего другого."""
        if bot.brain.arch.role is Role.FLANKER:
            return True
        foes = self._foes()
        return bool(foes) and all(t.kind is VehicleKind.SPG for t in foes)

    def _arty_point(self, tank):
        """Ближайшая к боту засечка или None."""
        if not self._arty:
            return None
        x, y, _ = min(self._arty.values(),
                      key=lambda v: (v[0] - tank.x) ** 2 + (v[1] - tank.y) ** 2)
        return x, y

    # ---------- запросы ----------
    def current(self, bot):
        """Текущая точка поиска бота (для отладки) или None."""
        t = self._targets.get(id(bot))
        return None if t is None else (t[0], t[1])

    def guess_center(self, points):
        """Где, по мнению команды, центр противника: среднее известных точек или зона интереса."""
        if points:
            n = len(points)
            return sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
        return self._interest()

    def target_for(self, bot, tank, standoff_px=0.0):
        """Точка, куда боту ехать искать."""
        key = id(bot)
        cur = self._targets.get(key)
        if cur is not None and cur[4] != self._arty_stamp and self._hunts_arty(bot):
            cur = None
        if cur is not None:
            arrive = standoff_px + ARRIVE_M * PX_PER_M
            if (cur[0] - tank.x) ** 2 + (cur[1] - tank.y) ** 2 <= arrive * arrive:
                self._mark_checked(cur[0], cur[1], cur[3])
                cur = None
        if cur is None:
            x, y, why, ttl = self._choose(bot, tank)
            cur = self._targets[key] = [x, y, ttl, why, self._arty_stamp]
        return cur[0], cur[1]

    # ---------- выбор точки ----------
    def _choose(self, bot, tank):
        p = self.board.search_point((tank.x, tank.y))
        if self._hunts_arty(bot):
            p = self._arty_point(tank)
            if p is not None:
                return (*self._spread(bot, p), "arty", TTL_ARTY_S)
        if p is not None and not self._is_checked(*p):
            return (*self._spread(bot, p), "seen", TTL_SEEN_S)
        p = self._hear(tank)
        if p is not None:
            return (*self._spread(bot, p), "heard", HEAR_REFRESH_S)
        p = self._interest()
        if p is not None and not self._is_checked(*p):
            return (*self._spread(bot, p), "zone", TTL_ZONE_S)
        x, y = self._sweep(bot, tank)
        return x, y, "sweep", TTL_SWEEP_S

    def _mark_checked(self, x, y, why):
        if why == "heard":                 # шум движется: место осмотренным не считается
            return
        if why == "arty":                  # приехали на засечку: она отработана
            r2 = (CHECKED_M * PX_PER_M) ** 2
            for key in [k for k, v in self._arty.items() if (v[0] - x) ** 2 + (v[1] - y) ** 2 <= r2]:
                del self._arty[key]
        self._checked.append([x, y, CHECKED_TTL_S])
        self.board.forget_near(x, y, CHECKED_M * PX_PER_M)

    def _is_checked(self, x, y):
        r2 = (CHECKED_M * PX_PER_M) ** 2
        return any((x - c[0]) ** 2 + (y - c[1]) ** 2 < r2 for c in self._checked)

    def _foes(self):
        return [t for t in self.fleet.vehicles if t.alive and t.team is not self.team]

    def _hear(self, tank):
        """Грубая оценка положения ближайшего шумящего врага. Оценка стоит на месте HEAR_REFRESH_S секунд."""
        best, best_d = None, None
        reach = HEAR_M * PX_PER_M
        for t in self._foes():
            d = math.hypot(t.x - tank.x, t.y - tank.y)
            if d > reach or (best_d is not None and d >= best_d):
                continue
            noisy = abs(t.speed_kmh) >= HEAR_MIN_KMH or getattr(t, "since_shot", 999.0) <= HEAR_SHOT_S
            if noisy:
                best, best_d = t, d
        if best is None:
            return None
        est = self._sound.get(id(best))
        if est is None:
            err = (HEAR_ERR_K * best_d + HEAR_ERR_MIN_M * PX_PER_M) * math.sqrt(self.rng.random())
            a = self.rng.uniform(0.0, TAU)
            est = self._sound[id(best)] = [best.x + math.cos(a) * err, best.y + math.sin(a) * err,
                                           HEAR_REFRESH_S]
        return est[0], est[1]

    def _interest(self):
        """Зона интереса: подсказка режима с ошибкой, которая растёт, пока команда никого не видела."""
        if self.hint is None:
            return None
        z = self._zone
        if z is None:
            p = self.hint()
            if p is None:
                return None
            since = self.board.clock - self.board.last_contact
            err = clamp(HINT_ERR_MIN_M + HINT_ERR_GROW_MS * since, HINT_ERR_MIN_M, HINT_ERR_MAX_M) * PX_PER_M
            a = self.rng.uniform(0.0, TAU)
            r = err * math.sqrt(self.rng.random())
            x, y = self._inside(p[0] + math.cos(a) * r, p[1] + math.sin(a) * r)
            z = self._zone = [x, y, ZONE_CACHE_S]
        return z[0], z[1]

    def _sweep(self, bot, tank):
        """Обход карты: случайные неосмотренные точки, берётся ближайшая к боту."""
        margin = SWEEP_MARGIN_M * PX_PER_M
        hw, hh = WORLD.half_w_px - margin, WORLD.half_h_px - margin
        taken = [(v[0], v[1]) for k, v in self._targets.items() if k != id(bot)]
        gap2 = (SWEEP_ASSIGN_GAP_M * PX_PER_M) ** 2
        best, best_d = None, None
        for _ in range(SWEEP_TRIES):
            x, y = self.rng.uniform(-hw, hw), self.rng.uniform(-hh, hh)
            if self._is_checked(x, y):
                continue
            if any((x - tx) ** 2 + (y - ty) ** 2 < gap2 for tx, ty in taken):
                continue
            if self.terrain.speed_factor(x, y) < 0.99 or self.terrain.blocks_obb((x, y, 150.0, 150.0, 0.0)):
                continue
            d = (x - tank.x) ** 2 + (y - tank.y) ** 2
            if best_d is None or d < best_d:
                best, best_d = (x, y), d
        if best is None:
            return self._inside(self.rng.uniform(-hw, hw), self.rng.uniform(-hh, hh))
        return best

    def _spread(self, bot, p):
        """Каждому боту свой «лепесток» вокруг общей точки, чтобы не толпились."""
        a = math.radians((id(bot) >> 4) % 360)
        r = SPREAD_M * PX_PER_M
        return self._inside(p[0] + math.cos(a) * r, p[1] + math.sin(a) * r)

    @staticmethod
    def _inside(x, y):
        mx = WORLD.half_w_px - INSIDE_MARGIN_M * PX_PER_M
        my = WORLD.half_h_px - INSIDE_MARGIN_M * PX_PER_M
        return clamp(x, -mx, mx), clamp(y, -my, my)