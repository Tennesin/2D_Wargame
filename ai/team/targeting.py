"""ai/team/targeting.py — выбор цели ботом по роли: ценность, остаток HP, возможность пробить, дистанция."""
import math
import random

from engine import PX_PER_M, VehicleKind, bearing_deg, clamp, shortest_angle_diff
from ..tactics.gunnery import damage_by_aspect, NO_DAMAGE
from ..tactics.positioning import has_line
from .roles import ROLE_PROFILES, BACK_ROLES, role_of

HOLD_MIN_S = 1.5             # не пересматривать цель чаще
HOLD_SPREAD_S = 0.5          # разброс, чтобы боты не переключались в один кадр
SWITCH_MARGIN_M = 10.0       # новая цель должна быть лучше старой хотя бы на столько
NO_LINE_PENALTY_M = 20.0     # враг за стеной или камнем (для САУ не действует)
AIMING_DEG = 15.0            # его башня смотрит на меня
AIMING_BONUS_M = 12.0
FOCUS_BONUS_M = 6.0          # небольшой бонус общей цели команды

# --- возможность пробить ---
PIERCE_W_M = 20.0            # штраф за слабое пробитие (умножается на 1 - доля урона)
NO_PIERCE_PENALTY_M = 45.0   # не пробить ни с какой грани
BEST_ASPECT_SHARE = 0.4      # у не-фланговых: доля «лучшей грани» в оценке (остальное: нынешний ракурс)

# --- САУ ---
DEAD_ZONE_PENALTY_M = 80.0   # цель в мёртвой зоне
OUT_OF_RANGE_PENALTY_M = 40.0
STILL_BONUS_M = 10.0         # неподвижная цель
STILL_REF_KMH = 15.0         # со скоростью от этой цель считается движущейся
CLUSTER_BONUS_M = 6.0        # за каждого врага в радиусе взрыва рядом с целью (не больше трёх)

def _aspect_fraction(me, enemy, profile):
    """Доля урона, которую я нанесу по врагу: по нынешнему ракурсу и (по роли) по лучшей грани."""
    by = damage_by_aspect(me, enemy)
    seen = abs(shortest_angle_diff(bearing_deg(enemy.x, enemy.y, me.x, me.y), enemy.hull_angle))
    now = by["front"] if seen < 60.0 else (by["side"] if seen < 120.0 else by["rear"])
    best = max(by.values())
    if profile.pierce_best:
        return best
    return (1.0 - BEST_ASPECT_SHARE) * now + BEST_ASPECT_SHARE * best

def _arty_terms(me, enemy, enemies, dist_px):
    """Слагаемые цели для САУ: мёртвая зона, неподвижность, скученность. Стены не мешают (навесной огонь)."""
    s = me.spec
    pen = 0.0
    if dist_px < s.RANGE_MIN_PX * 1.05:
        pen += DEAD_ZONE_PENALTY_M
    elif dist_px > s.RANGE_MAX_PX * 0.98:
        pen += OUT_OF_RANGE_PENALTY_M + (dist_px - s.RANGE_MAX_PX) / PX_PER_M
    still = 1.0 - min(abs(enemy.speed_kmh), STILL_REF_KMH) / STILL_REF_KMH
    pen -= STILL_BONUS_M * still
    r = s.shell_stats.outer_radius_px
    near = sum(1 for o in enemies if o is not enemy and math.hypot(o.x - enemy.x, o.y - enemy.y) < r)
    pen -= CLUSTER_BONUS_M * min(near, 3)
    return pen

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
            profile = ROLE_PROFILES[bot.brain.arch.role]
            scores = {id(e): self._score(me, e, enemies, ctx, profile) for e in enemies}
            best = min(enemies, key=lambda e: scores[id(e)])
            if current is not None and scores[id(current)] - scores[id(best)] < SWITCH_MARGIN_M:
                best = current

        bot.target = best
        bot.retarget_in = HOLD_MIN_S + self.rng.random() * HOLD_SPREAD_S
        return best

    @staticmethod
    def _score(me, enemy, enemies, ctx, profile):
        """«Условные метры»: чем меньше, тем желаннее цель."""
        dist_px = math.hypot(enemy.x - me.x, enemy.y - me.y)
        score = dist_px / PX_PER_M * profile.dist_k

        if me.kind is VehicleKind.SPG:
            score += _arty_terms(me, enemy, enemies, dist_px)
        else:
            if not has_line(ctx, me, enemy):
                score += NO_LINE_PENALTY_M
            off = shortest_angle_diff(bearing_deg(enemy.x, enemy.y, me.x, me.y), enemy.turret_angle)
            if abs(off) <= AIMING_DEG:
                score -= AIMING_BONUS_M
            frac = _aspect_fraction(me, enemy, profile)
            score += NO_PIERCE_PENALTY_M if frac < NO_DAMAGE else PIERCE_W_M * (1.0 - min(1.0, frac))

        score -= profile.finish_m * (1.0 - clamp(enemy.hp / enemy.max_hp, 0.0, 1.0))
        if role_of(enemy) in BACK_ROLES:
            score -= profile.rear_bonus_m
        board = ctx.board
        if board is not None:
            score -= profile.threat_m * board.threat_of(enemy)
            if enemy is board.shared_target:
                score -= FOCUS_BONUS_M
        return score