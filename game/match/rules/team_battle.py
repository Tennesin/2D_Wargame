"""game/match/rules/team_battle.py — командный бой: две симметричные команды по x танков."""
import random

from ai import ARCHETYPES, MIRROR_COLOR
from engine import ENEMY_TEAM, PLAYER_TEAM, PX_PER_M, WORLD, bearing_deg
from world import SpawnFinder
from ...content import texts
from ...state.modes import MODE_TEAM
from ..units import make_mirror_unit, make_pair
from .base import GameRules

FORMATION_REACH = 0.70       # на какой доле полуразмера карты (по длинной оси) стоит команда
SLOT_GAP_M = 14.0            # расстояние между соседними танками в строю, м
FIND_RADII_M = (25.0, 60.0, 120.0)   # радиусы поиска свободного места, пробуются по очереди
BOT_BUDGET_K = 1.0           # цена бота относительно цены танка игрока
EXCLUDED_KEYS = ()           # архетипы, которых нет в командном бою (например, ("artillery",))
FALLBACK_KEY = "universal"   # если все разрешённые архетипы исключены
REPEAT_K = 0.5               # каждый повтор архетипа в команде вдвое менее вероятен

C_GOOD = (110, 220, 110)
C_BAD = (240, 80, 70)
C_DIM = (170, 176, 186)

class TeamBattleRules(GameRules):
    key = MODE_TEAM

    def __init__(self, session, rng=None):
        self.session = session
        self.rng = rng or random.Random()
        self.size = int(session.team_size)
        self.outcome = None
        self._match = None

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

    def _slots(self):
        """Точки команды игрока и противников. Противник в слоте i стоит в точке,
        отражённой через центр карты от точки союзника в том же слоте."""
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
        raise RuntimeError(f"TeamBattleRules: нет места для техники у точки ({x:.0f}, {y:.0f})")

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

    # ---------- конец боя ----------
    def update(self, dt):
        if self.outcome is not None:
            return
        fleet = self._match.fleet
        mine = fleet.team_vehicles(PLAYER_TEAM)
        foes = fleet.team_vehicles(ENEMY_TEAM)
        if mine and foes:
            return
        if not mine and not foes:
            self.outcome, text, color = "draw", texts.TEAM_DRAW, C_DIM
        elif mine:
            self.outcome, text, color = "win", texts.TEAM_WIN, C_GOOD
        else:
            self.outcome, text, color = "lose", texts.TEAM_LOSE, C_BAD
        self._match.ctx.notifier.say(text, color)        # временно: нормальный экран итога будет в этапе 7