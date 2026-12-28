"""ai/chooser.py — выбор намерения по баллам."""
import math

from engine import shortest_angle_diff, bearing_deg, clamp
from .intent import Intent
from .tactics.gunnery import evaluate_matchup, outflank_feasibility
from .team.roles import FRONT_ROLES

INTENT_STICKY = 0.4          # бонус к баллу текущего намерения (против дрожания решений)
IN_RANGE_K = 1.3             # «в зоне боя»: дистанция не больше engage * этого
FLANKED_ANGLE_DEG = 60.0     # геометрически уже сбоку или сзади (нужно для укрытий)
DUEL_CLAMP = 2.0             # потолок оценки дуэли в лоб (log2)
GAIN_CLAMP = 3.0             # потолок выигрыша от фланга (log2)
ENGAGE_BASE, ENGAGE_DUEL_K = 1.0, 0.5
ENGAGE_IN_RANGE, ENGAGE_OUT_RANGE = 0.8, -0.6
ADVANCE_BASE = 0.8
ADVANCE_IN_RANGE, ADVANCE_OUT_RANGE = -0.4, 0.6
FLANK_BLOCKED = -9.0         # фланг запрещён
FLANK_GAIN_K, FLANK_DUEL_K, FLANK_BASE = 1.2, 0.5, -0.6
FUTILE_ENGAGE_PENALTY = 3.0
FUTILE_ADVANCE_PENALTY = 1.5
FUTILE_FLANK_BONUS = 2.5
COVER_REACH_K = 1.1          # укрытие рассматриваем, если враг достаёт: дистанция <= дальность * этого
COVER_FEAR_DUEL_K = 0.8      # страх от проигрышного матчапа
COVER_FEAR_LOW_HP = 3.0      # базовый страх при HP ниже порога архетипа
COVER_FEAR_LOW_HP_K = 2.5    # плюс растёт по мере падения HP
COVER_FEAR_TRAPPED = 2.5     # бить нечем, а обходить уже некуда
COVER_BASE = -1.0
SQUAD_FLANK_BONUS = 1.0      # игрок занят другим ботом: заходить сбоку выгоднее
FRONT_SLOW_K = 1.1           # враг не быстрее меня * это: фронту от него прятаться незачем
OUTNUMBERED_FEAR = 2.0       # в меньшинстве охотнее уходим в укрытие

class ChooserMixin:

    @staticmethod
    def _seen_from(me, enemy):
        """Под каким углом к лбу цели я нахожусь: 0 лоб, 90 борт, 180 корма."""
        return abs(shortest_angle_diff(
            bearing_deg(enemy.x, enemy.y, me.x, me.y), enemy.hull_angle))

    def _in_position(self, seen_from):
        """Я там, где хочет быть мой архетип, или в ещё более выгодном месте?"""
        return seen_from >= self.arch.aspect_deg - self.arch.aspect_tol_deg

    def _matchup(self, me, enemy):
        """Матчап зависит от HP, поэтому пересчитываем при смене «ведра» 10% у любого из танков."""
        key = (int(10 * me.hp / me.max_hp), int(10 * enemy.hp / enemy.max_hp), id(me.spec), id(enemy.spec))
        if key != self._m_key:
            self._m_key = key
            self._m = evaluate_matchup(me, enemy)
        return self._m

    def _choose(self, me, enemy, dist, engage, futile, focus=None, board=None):
        m = self._matchup(me, enemy)
        seen_from = self._seen_from(me, enemy)
        flanked = seen_from > FLANKED_ANGLE_DEG
        in_position = self._in_position(seen_from)
        in_range = dist <= engage * IN_RANGE_K

        duel = clamp(math.log2(m.front_ratio), -DUEL_CLAMP, DUEL_CLAMP)
        gain = clamp(math.log2(m.flank_ratio / m.front_ratio), 0.0, GAIN_CLAMP)
        mobility = outflank_feasibility(me, enemy, dist)

        flank_blocked = in_position or self._clock < self._flank_block_until
        scores = {
            Intent.ENGAGE: (ENGAGE_BASE + ENGAGE_DUEL_K * duel
                            + (ENGAGE_IN_RANGE if in_range else ENGAGE_OUT_RANGE)),
            Intent.ADVANCE: ADVANCE_BASE + (ADVANCE_IN_RANGE if in_range else ADVANCE_OUT_RANGE),
            Intent.FLANK: (FLANK_BLOCKED if flank_blocked else
                           self.arch.flank_bias + self.arch.aspect_drive
                           + FLANK_GAIN_K * gain * mobility - FLANK_DUEL_K * duel + FLANK_BASE),
        }
        if futile:
            scores[Intent.ENGAGE] -= FUTILE_ENGAGE_PENALTY
            scores[Intent.ADVANCE] -= FUTILE_ADVANCE_PENALTY
            if not in_position:
                scores[Intent.FLANK] += FUTILE_FLANK_BONUS

        outnumbered = board is not None and board.outnumbered
        stubborn = (self.arch.role in FRONT_ROLES and not outnumbered
                    and enemy.spec.v_avg <= me.spec.v_avg * FRONT_SLOW_K)

        if (self.cover.available and not stubborn
                and dist <= enemy.spec.SHELL_RANGE_PX * COVER_REACH_K):
            fear = COVER_FEAR_DUEL_K * max(0.0, -duel)
            low = self.arch.retreat_hp
            hp_frac = me.hp / me.max_hp if me.max_hp > 0 else 1.0
            if low > 0.0 and hp_frac < low:
                fear += COVER_FEAR_LOW_HP + COVER_FEAR_LOW_HP_K * (1.0 - hp_frac / low)
            if futile and flanked:
                fear += COVER_FEAR_TRAPPED
            if outnumbered:
                fear += OUTNUMBERED_FEAR
            scores[Intent.COVER] = self.arch.cover_bias + fear + COVER_BASE

        busy = focus is not None and focus is not me
        if board is not None and board.pinned(me, enemy):
            busy = True
        if busy and not flank_blocked:
            scores[Intent.FLANK] += SQUAD_FLANK_BONUS
        if self.intent in scores:
            scores[self.intent] += INTENT_STICKY
        return max(scores, key=scores.get)