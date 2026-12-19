"""game/match/rules/team_battle.py — командный бой: две симметричные команды по x танков."""
import random

from ai import ARCHETYPES, MIRROR_COLOR
from engine import ENEMY_TEAM, PLAYER_TEAM, PX_PER_M, WORLD, bearing_deg
from world import SpawnFinder
from ...content import texts
from ...state.modes import MODE_TEAM
from ..units import make_mirror_unit, make_pair
from .base import GameRules, PlacementError

FORMATION_REACH = 0.70       # на какой доле полуразмера карты (по длинной оси) стоит команда
SLOT_GAP_M = 14.0            # расстояние между соседними танками в строю, м
FIND_RADII_M = (25.0, 60.0, 120.0, 200.0)
BOT_BUDGET_K = 1.0           # цена бота относительно цены танка игрока
EXCLUDED_KEYS = ()           # архетипы, которых нет в командном бою (например, ("artillery",))
FALLBACK_KEY = "universal"   # если все разрешённые архетипы исключены
REPEAT_K = 0.5               # каждый повтор архетипа в команде вдвое менее вероятен
COUNTDOWN_S = 3.0            # пауза перед боем, с
DRAW_MARGIN = 0.05           # по истечении времени: разница долей HP меньше этой = ничья

class TeamBattleRules(GameRules):
    key = MODE_TEAM

    def __init__(self, session, rng=None):
        self.session = session
        self.rng = rng or random.Random()
        self.size = int(session.team_size)
        self.outcome = None
        self.by_time = False                   # True: исход объявлен по истечении времени
        self.countdown_left = COUNTDOWN_S
        self.limit_s = session.settings.team_time_min * 60.0
        self.time_left = self.limit_s
        self._match = None
        self._max_hp = {}                      # команда -> суммарный запас HP на старте
        self._start = {}

    @property
    def frozen(self):
        return self.countdown_left > 0.0 or self.outcome is not None

    def final_outcome(self):
        """Досрочный выход из боя считается поражением."""
        return self.outcome or "lose"

    # ---------- расстановка ----------
    def setup(self, match):
        self._match = match
        fleet = match.fleet
        finder = SpawnFinder(match.terrain, blockers=[match.walls.blocks_obb, fleet.blocks_obb])
        mine, theirs = self._slots()
        slot = self.rng.randrange(self.size)             # место игрока в строю

        self._place(finder, match.player, mine[slot])
        mirror = make_mirror_unit(self.session, ENEMY_TEAM, MIRROR_COLOR,
                                  random.Random(self.rng.random()), texts.TEAM_MIRROR_TITLE)
        self._add(finder, fleet, mirror, theirs[slot])

        budget = self.session.spec().cost * BOT_BUDGET_K
        free = [i for i in range(self.size) if i != slot]
        self.rng.shuffle(free)
        for i, key in zip(free, self._pick_keys(self.size - 1)):
            ally, enemy = make_pair(key, budget, self.rng)
            self._add(finder, fleet, ally, mine[i])
            self._add(finder, fleet, enemy, theirs[i])

        for team in (PLAYER_TEAM, ENEMY_TEAM):
            tanks = fleet.team_vehicles(team)
            self._max_hp[team] = sum(t.max_hp for t in tanks)
            self._start[team] = (sum(t.x for t in tanks) / len(tanks), sum(t.y for t in tanks) / len(tanks))

    def _slots(self):
        """Точки команды игрока и противников."""
        hw, hh = WORLD.half_w_px, WORLD.half_h_px
        if hw >= hh:
            axis, lat, reach = (1.0, 0.0), (0.0, 1.0), hw * FORMATION_REACH
        else:
            axis, lat, reach = (0.0, 1.0), (1.0, 0.0), hh * FORMATION_REACH
        side = self.rng.choice((-1.0, 1.0))
        gap = SLOT_GAP_M * PX_PER_M
        mine, theirs = [], []
        for i in range(self.size):
            off = (i - (self.size - 1) / 2.0) * gap
            x = side * axis[0] * reach + lat[0] * off
            y = side * axis[1] * reach + lat[1] * off
            mine.append((x, y))
            theirs.append((-x, -y))
        return mine, theirs

    def _place(self, finder, tank, point):
        """Ставит технику у точки лицом к центру карты, расширяя поиск, пока место не найдётся."""
        x, y = point
        heading = bearing_deg(x, y, 0.0, 0.0)
        for radius in FIND_RADII_M:
            spot = finder.find_near(tank, x, y, radius, heading=heading, rng=self.rng)
            if spot is not None:
                tank.place_at(spot)
                return
        raise PlacementError(f"TeamBattleRules: нет места для техники у точки ({x:.0f}, {y:.0f})")

    def _add(self, finder, fleet, bot, point):
        self._place(finder, bot.tank, point)
        fleet.bots.append(bot)                           # следующая машина увидит эту как препятствие

    # ---------- архетипы ----------
    def _pick_keys(self, count):
        allowed = self.session.prefs.enabled_keys()
        pool = [k for k in ARCHETYPES if k in allowed and k not in EXCLUDED_KEYS] or [FALLBACK_KEY]
        picked = []
        for _ in range(count):
            weights = [ARCHETYPES[k].spawn_weight * REPEAT_K ** picked.count(k) for k in pool]
            picked.append(self.rng.choices(pool, weights=weights)[0])
        return picked

    # ---------- ход боя ----------

    def interest_point(self, team, fleet):
        """Обе команды знают, где расставился противник (расстановка зеркальна)."""
        return self._start.get(ENEMY_TEAM if team is PLAYER_TEAM else PLAYER_TEAM)

    def update(self, dt):
        if self.outcome is not None:
            return
        if self.countdown_left > 0.0:
            self.countdown_left = max(0.0, self.countdown_left - dt)
            return

        self.time_left = max(0.0, self.time_left - dt)
        fleet = self._match.fleet
        mine = fleet.team_vehicles(PLAYER_TEAM)
        foes = fleet.team_vehicles(ENEMY_TEAM)
        if not mine or not foes:
            self.outcome = "draw" if not mine and not foes else ("win" if mine else "lose")
        elif self.time_left <= 0.0:
            self.by_time = True
            self.outcome = self._judge_by_hp()

    def _hp_share(self, team):
        """Доля здоровья команды от стартового запаса (выбывшие дают 0)."""
        alive = self._match.fleet.team_vehicles(team)
        return sum(t.hp for t in alive) / self._max_hp[team]

    def _judge_by_hp(self):
        diff = self._hp_share(PLAYER_TEAM) - self._hp_share(ENEMY_TEAM)
        if abs(diff) < DRAW_MARGIN:
            return "draw"
        return "win" if diff > 0.0 else "lose"