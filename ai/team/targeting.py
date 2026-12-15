"""ai/team/targeting.py — выбор цели ботом: ближайший удобный враг с гистерезисом."""
import math
import random

from engine import PX_PER_M, bearing_deg, shortest_angle_diff
from ..tactics.positioning import has_line

HOLD_MIN_S = 1.5             # не пересматривать цель чаще
HOLD_SPREAD_S = 0.5          # разброс, чтобы боты не переключались в один кадр
SWITCH_MARGIN_M = 10.0       # новая цель должна быть лучше старой хотя бы на столько
NO_LINE_PENALTY_M = 20.0     # враг за стеной или камнем
AIMING_DEG = 15.0            # его башня смотрит на меня
AIMING_BONUS_M = 12.0

class TargetSelector:
    def __init__(self):
        self.rng = random.Random()

    def pick(self, dt, bot, enemies, ctx):
        """Цель бота или None. Состояние хранится в самом Bot."""
        current = bot.target if bot.target in enemies else None
        bot.retarget_in = max(0.0, bot.retarget_in - dt)
        if current is not None and (bot.retarget_in > 0.0 or len(enemies) == 1):
            return current
        if not enemies:
            bot.target = None
            return None

        best = enemies[0]
        if len(enemies) > 1:
            me = bot.tank
            scores = {id(e): self._score(me, e, ctx) for e in enemies}
            best = min(enemies, key=lambda e: scores[id(e)])
            if current is not None and scores[id(current)] - scores[id(best)] < SWITCH_MARGIN_M:
                best = current

        bot.target = best
        bot.retarget_in = HOLD_MIN_S + self.rng.random() * HOLD_SPREAD_S
        return best

    @staticmethod
    def _score(me, enemy, ctx):
        """«Условные метры»: чем меньше, тем желаннее цель."""
        score = math.hypot(enemy.x - me.x, enemy.y - me.y) / PX_PER_M
        if not has_line(ctx, me, enemy):
            score += NO_LINE_PENALTY_M
        off = shortest_angle_diff(bearing_deg(enemy.x, enemy.y, me.x, me.y), enemy.turret_angle)
        if abs(off) <= AIMING_DEG:
            score -= AIMING_BONUS_M
        return score