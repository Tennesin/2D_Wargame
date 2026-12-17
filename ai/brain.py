"""ai/brain.py — мозг бота: кадр и общее решение. Манёвры, выбор намерения и огонь лежат в миксинах."""
import math

from engine import VehicleCommand, PX_PER_M, heading_vector, bearing_deg
from .intent import Intent
from .gunner import GunnerMixin
from .chooser import ChooserMixin
from .maneuver import ManeuverMixin
from .movement.navigator import Navigator
from .movement.steering import steer_to, StuckGuard
from .tactics.gunnery import lead_point, preferred_distance_m, best_hull_heading
from .tactics.breach import BreachPlanner
from .tactics.cover_planner import CoverPlanner, COVER_RETRY_S
from .tactics.positioning import FirePositionPlanner, has_line
from .team.avoidance import AllyAvoider, approach_limit
from .team.roles import ROLE_PROFILES

FLANK_GIVEUP_S = 14.0        # дольше этого к позиции не пробиваемся
FLANK_COOLDOWN_S = 8.0       # пауза в обходах после неудачи
HOLD_MIN_S = 1.5             # минимальное время удержания намерения
HOLD_SPREAD_S = 1.0
ENGAGE_FAR_K = 1.15          # дальше engage * этого: подъезжаем
ENGAGE_NEAR_K = 0.6          # ближе engage * этого: сдаём назад
SLOT_FAR_K = 2.0             # дальше engage * этого едем к своему сектору
SLOT_RING_K = 1.2

class BotBrain(ManeuverMixin, ChooserMixin, GunnerMixin):
    def __init__(self, arch, skill, rng):
        self.arch, self.skill, self.rng = arch, skill, rng
        self.profile = ROLE_PROFILES[arch.role]
        self.intent = Intent.ADVANCE
        self.stuck = StuckGuard()
        self.avoid = AllyAvoider()
        self.nav = Navigator(rng)
        self.cover = CoverPlanner(self.nav)
        self.breach = BreachPlanner()
        self.firepos = FirePositionPlanner()
        self._clock = 0.0
        self._hold = 0.0
        self._think_in = rng.uniform(0.0, 1.0 / skill.think_hz)
        self._heading, self._go = 0.0, 0.0
        self._keep_px = 0.0                  # ближе этого к цели не подъезжаем (0: без ограничения)
        self._first_frame = True
        self._flank_t = 0.0
        self._flank_block_until = 0.0
        self._flank_side = rng.choice((-1, 1))
        self._react_left = None
        self._futile_t = 0.0
        self._was_reversing = False
        self._banned = ()
        self._m_key = None
        self._m = None

    def on_target_changed(self):
        """Всё, что было посчитано про старую цель, больше не годится."""
        if self.intent is Intent.BREACH:
            self._stop_breach()
        elif self.intent is Intent.COVER:
            self.cover.abort(COVER_RETRY_S)
        self.intent = Intent.ADVANCE
        self._hold = self._think_in = 0.0
        self._react_left = None
        self._futile_t = self._flank_t = self._flank_block_until = 0.0
        self._keep_px = 0.0
        self._m_key = None
        self.firepos.invalidate()
        self.nav.invalidate()

    def think(self, dt, me, enemy, ctx):
        if not enemy.alive:
            return VehicleCommand()
        if self._first_frame:
            self._first_frame = False
            self._heading = me.hull_angle

        self._clock += dt
        self._hold -= dt
        self._think_in -= dt
        for part in (self.nav, self.cover, self.breach, self.firepos):
            part.tick(dt)
        if self._think_in <= 0.0:
            self._think_in += 1.0 / self.skill.think_hz
            self._decide(me, enemy, ctx)
            self._pick_ammo(me, enemy)

        aim = (self.breach.point if self.intent is Intent.BREACH
               else lead_point(me, enemy, self.skill.lead_k))

        heading = self._heading
        if self._go == 0.0:                  # стоим: доворачиваем корпус, если цель вне сектора орудия
            off = me.hull_offset_to(*aim)
            if off != 0.0:
                heading = me.hull_angle + off

        heading, go = self.avoid.adjust(dt, me, heading, self._go, ctx)
        if go * self._go > 0.0:              # не трогаем, если уже тормозим перед союзником
            go = approach_limit(me, heading, go, ctx, enemy, self._keep_px)
        throttle, steer = steer_to(me, heading, go)
        pushing = (throttle != 0.0 or steer != 0.0 or self.nav.stranded) and not me.stunned
        reversing = self.stuck.update(dt, me, pushing, self.rng)
        if reversing:
            if not self._was_reversing:
                self.nav.remember_stuck(me)
            throttle, steer = -1.0, self.stuck.turn
        self._was_reversing = reversing

        fire = self._gunnery(dt, me, enemy, ctx, aim)
        return VehicleCommand(throttle=throttle, steer=steer, aim_point=aim, fire=fire)

    def _decide(self, me, enemy, ctx):
        self._keep_px = 0.0
        self._banned = self._splash_banned(me, enemy, ctx)
        if self._evade(me, ctx):
            return
        dist = math.hypot(enemy.x - me.x, enemy.y - me.y)
        engage = preferred_distance_m(me, enemy, self.arch.engage_dist_m, self.arch.edge_k) * PX_PER_M
        tick = 1.0 / self.skill.think_hz
        futile = self._update_futile(me, enemy, dist, tick)
        board = ctx.board
        focus = board.focus(enemy) if board is not None else None

        if self.intent is Intent.BREACH:
            if self.breach.finished():
                self._stop_breach()
            else:
                self._heading, self._go = self.breach.move(me)
                return

        if self.intent is Intent.COVER and self._run_cover(me, enemy, ctx, dist, tick):
            return

        arrived = self.intent is Intent.FLANK and self._in_position(self._seen_from(me, enemy))
        if self.intent is Intent.FLANK:
            self._flank_t += tick
            if self._flank_t > FLANK_GIVEUP_S:
                self._flank_block_until = self._clock + FLANK_COOLDOWN_S
                self._hold = 0.0

        if self._hold <= 0.0 or arrived or (futile and self.intent in (Intent.ENGAGE, Intent.ADVANCE)):
            intent = self._choose(me, enemy, dist, engage, futile, focus)
            if intent is Intent.COVER and not self.cover.begin(me, enemy, ctx):
                self.cover.block(COVER_RETRY_S)
                intent = self._choose(me, enemy, dist, engage, futile, focus)
            if intent is not self.intent:
                self.nav.invalidate()
                self.firepos.invalidate()
                if intent is Intent.FLANK:
                    self._flank_side = self._pick_flank_side(me, enemy, ctx)
                    self._flank_t = 0.0
            self.intent = intent
            self._hold = HOLD_MIN_S + self.rng.random() * HOLD_SPREAD_S
            if intent is Intent.COVER and self._run_cover(me, enemy, ctx, dist, 0.0):
                return

        if self.intent is Intent.FLANK:
            goal, go = self._aspect_goal(me, enemy, engage), 1.0
        else:
            goal, go = (enemy.x, enemy.y), 1.0
            if self.intent is Intent.ENGAGE:
                go = (1.0 if dist > engage * ENGAGE_FAR_K
                      else (-1.0 if dist < engage * ENGAGE_NEAR_K else 0.0))

        if self.arch.standoff and self.intent in (Intent.ADVANCE, Intent.ENGAGE, Intent.FLANK):
            goal, go = self._standoff(me, enemy, ctx, dist, engage, goal, go)
        elif self.intent is Intent.ADVANCE:
            slot = board.slot(self) if board is not None else None
            if slot is not None and dist > engage * SLOT_FAR_K:
                sx, sy = heading_vector(slot)
                goal = (enemy.x + sx * engage * SLOT_RING_K, enemy.y + sy * engage * SLOT_RING_K)

        # видим врага и уже достаточно близко: дальше не едем
        if self.intent in (Intent.ADVANCE, Intent.ENGAGE) and has_line(ctx, me, enemy):
            self._keep_px = max(engage * self.profile.keep_k,
                                me.spec.SHELL_RANGE_PX * self.profile.range_k)
            if go > 0.0 and dist <= self._keep_px:
                go = 0.0

        want = bearing_deg(me.x, me.y, *goal)
        if go > 0.0:
            res = self._drive(me, ctx, goal, want)
            if res is None:                                   # начался прорыв
                return
            want, go = res
        elif go == 0.0 and self.intent in (Intent.ENGAGE, Intent.ADVANCE):
            if self._try_breach(me, ctx, want, dist):
                return
            if me.spec.TURRET_ARC_DEG >= 360.0:
                want = best_hull_heading(me, enemy, want)
        if go < 0.0 and Navigator.rear_blocked(me, ctx):
            go = 0.0
        self._heading, self._go = want, go