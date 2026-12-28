"""ai/brain.py — мозг бота: кадр и общее решение. Манёвры, выбор намерения и огонь лежат в миксинах."""
import math

from engine import VehicleCommand, PX_PER_M, heading_vector, bearing_deg, clamp
from .intent import Intent
from .gunner import GunnerMixin
from .chooser import ChooserMixin, FRONT_SLOW_K
from .maneuver import ManeuverMixin
from .teamwork import TeamworkMixin
from .movement.navigator import Navigator
from .movement.steering import steer_to, StuckGuard
from .tactics.gunnery import lead_point, preferred_distance_m, best_hull_heading
from .tactics.breach import BreachPlanner
from .tactics.cover_planner import CoverPlanner, COVER_RETRY_S
from .tactics.flanking import FlankPlanner
from .tactics.positioning import FirePositionPlanner, has_line
from .team.avoidance import AllyAvoider, approach_limit
from .team.roles import ROLE_PROFILES, FRONT_ROLES, BACK_ROLES, Role

FLANK_GIVEUP_S = 14.0        # дольше этого к позиции не пробиваемся
FLANK_COOLDOWN_S = 8.0       # пауза в обходах после неудачи
HOLD_MIN_S = 1.5             # минимальное время удержания намерения
HOLD_SPREAD_S = 1.0
ENGAGE_FAR_K = 1.15          # дальше engage * этого: подъезжаем
ENGAGE_NEAR_K = 0.6          # ближе engage * этого: сдаём назад
SLOT_FAR_K = 2.0             # дальше engage * этого едем к своему сектору
SLOT_RING_K = 1.2

SEARCH_PATIENCE_S = 4.0      # прятавшийся бот ждёт столько, прежде чем выйти на поиск
SEARCH_SWEEP_DEG = 35.0      # стоя в поиске, башня качается на столько градусов
SEARCH_AIM_PX = 3000.0       # на каком расстоянии ставится точка прицела при поиске
NOTICE_MIN_LOST_S = 2.0      # цель найдена после поиска дольше этого: бот «соображает»
NOTICE_PER_S = 0.1           # секунд задержки выстрела на каждую секунду поиска
NOTICE_MAX_S = 1.0

class BotBrain(TeamworkMixin, ManeuverMixin, ChooserMixin, GunnerMixin):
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
        self.flank = FlankPlanner(rng)
        self._clock = 0.0
        self._hold = 0.0
        self._think_in = rng.uniform(0.0, 1.0 / skill.think_hz)
        self._heading, self._go = 0.0, 0.0
        self._keep_px = 0.0                  # ближе этого к цели не подъезжаем (0: без ограничения)
        self._notice_s = 0.0                 # столько секунд после повторного обнаружения цели не стреляем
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
        # отход и кружение
        self._retreat_why = ""
        self._retreat_t = 0.0
        self._retreat_pt = None
        self._fire_foe = None
        self._crossfire_until = 0.0
        self._stage_t = 0.0
        self._orbit_block_until = 0.0

    def on_target_changed(self):
        """Всё, что было посчитано про старую цель, больше не годится."""
        if self.intent is Intent.BREACH:
            self._stop_breach()
        elif self.intent is Intent.COVER:
            self.cover.abort(COVER_RETRY_S)
        if self.intent is not Intent.RETREAT:        # отход от цели не зависит
            self.intent = Intent.ADVANCE
        self._hold = self._think_in = 0.0
        self._react_left = None
        self._futile_t = self._flank_t = self._flank_block_until = 0.0
        self._stage_t = 0.0
        self._keep_px = 0.0
        self._m_key = None
        self.flank.reset()
        self.firepos.invalidate()
        self.nav.invalidate()

    def on_target_lost(self):
        """Цель потеряна из виду (жива, но не видна). Укрытие сохраняем: бот выжидает."""
        if self.intent is Intent.BREACH:
            self._stop_breach()
        elif self.intent is not Intent.COVER:
            self.intent = Intent.ADVANCE
        self._hold = self._think_in = 0.0
        self._react_left = None
        self._futile_t = self._flank_t = self._flank_block_until = 0.0
        self._stage_t = 0.0
        self._keep_px = 0.0
        self._m_key = None
        self.flank.reset()
        self.firepos.invalidate()
        self.nav.invalidate()

    def on_target_found(self, lost_s):
        """Цель снова замечена: чем дольше искали, тем дольше бот не стреляет."""
        self._notice_s = clamp((lost_s - NOTICE_MIN_LOST_S) * NOTICE_PER_S, 0.0, NOTICE_MAX_S)
        self._think_in = 0.0

    def search_standoff(self, me):
        """На каком расстоянии от точки поиска бот останавливается (у САУ не ноль)."""
        return 0.0

    def think(self, dt, me, enemy, ctx):
        if not enemy.alive:
            return VehicleCommand()
        if self._first_frame:
            self._first_frame = False
            self._heading = me.hull_angle

        self._clock += dt
        self._hold -= dt
        self._think_in -= dt
        for part in (self.nav, self.cover, self.breach, self.firepos, self.flank):
            part.tick(dt)
        if self._think_in <= 0.0:
            self._think_in += 1.0 / self.skill.think_hz
            self._decide(me, enemy, ctx)
            self._update_retreat_fire(me, ctx)
            foe = self._fire_target(enemy)
            if foe is not enemy:
                self._banned = self._splash_banned(me, foe, ctx)
            self._pick_ammo(me, foe)

        foe = self._fire_target(enemy)
        aim = (self.breach.point if self.intent is Intent.BREACH
               else lead_point(me, foe, self.skill.lead_k))
        return self._execute(dt, me, foe, ctx, aim, True)

    def _execute(self, dt, me, enemy, ctx, aim, fire):
        """Курс и газ -> руль, объезд, анти-застревание, огонь. enemy может быть None (поиск)."""
        heading = self._heading
        if self._go == 0.0:                  # стоим: доворачиваем корпус, если цель вне сектора орудия
            off = me.hull_offset_to(*aim)
            if off != 0.0:
                heading = me.hull_angle + off

        # при обходе цель тоже препятствие, в остальных случаях к ней подъезжаем
        ignore = None if (enemy is None or self.intent in (Intent.FLANK, Intent.RETREAT)) else enemy
        heading, go = self.avoid.adjust(dt, me, heading, self._go, ctx, ignore)
        if go * self._go > 0.0:
            go = approach_limit(me, heading, go, ctx, enemy, self._keep_px)
        throttle, steer = steer_to(me, heading, go)
        pushing = (throttle != 0.0 or steer != 0.0 or self.nav.stranded) and not me.stunned
        reversing = self.stuck.update(dt, me, pushing, self.rng)
        if reversing:
            if not self._was_reversing:
                self.nav.remember_stuck(me)
            throttle, steer = -1.0, self.stuck.turn
        self._was_reversing = reversing

        shoot = self._gunnery(dt, me, enemy, ctx, aim) if fire else False
        return VehicleCommand(throttle=throttle, steer=steer, aim_point=aim, fire=shoot)

    # ---------- поиск ----------
    def search(self, dt, me, point, ctx, lost_s=0.0):
        """Цели нет: едем к точке поиска, башня смотрит по курсу. Стреляем только по стене на пути."""
        if self._first_frame:
            self._first_frame = False
            self._heading = me.hull_angle
        self._clock += dt
        self._hold -= dt
        self._think_in -= dt
        for part in (self.nav, self.cover, self.breach, self.firepos, self.flank):
            part.tick(dt)
        if self.arch.role in BACK_ROLES and ctx.board is not None:       # поддержка не лезет вперёд строя
            limit = ctx.board.support_limit(me)
            if limit is not None:
                point = ctx.board.clamp_behind(point, limit)
        if self._think_in <= 0.0:
            self._think_in += 1.0 / self.skill.think_hz
            self._decide_search(me, ctx, point, lost_s)
            if self.intent is Intent.BREACH:
                self._pick_ammo(me, None)
        breaching = self.intent is Intent.BREACH
        aim = self.breach.point if breaching else self._search_aim(me, point)
        return self._execute(dt, me, None, ctx, aim, breaching)

    def _decide_search(self, me, ctx, point, lost_s):
        self._keep_px = 0.0
        self._banned = ()
        if self._evade(me, ctx):
            return
        if self.intent is Intent.BREACH:
            if self.breach.finished():
                self._stop_breach()
            else:
                self._heading, self._go = self.breach.move(me)
                return
        if self.intent is Intent.COVER:
            if lost_s < SEARCH_PATIENCE_S:                # пережидаем: враг может показаться
                self._heading, self._go = me.hull_angle, 0.0
                return
            self.cover.abort(COVER_RETRY_S)
        self.intent = Intent.ADVANCE
        want = bearing_deg(me.x, me.y, *point)
        res = self._drive(me, ctx, point, want)
        if res is None:                                   # начался прорыв стены
            return
        self._heading, self._go = res

    def _search_aim(self, me, point):
        """Башня смотрит по курсу движения; стоя на месте качается (у ПТ-САУ просто смотрит на точку)."""
        if self._go != 0.0:
            base, sweep = self._heading, 0.0
        else:
            base = bearing_deg(me.x, me.y, *point)
            sweep = (math.sin(self._clock * 0.9) * SEARCH_SWEEP_DEG
                     if me.spec.TURRET_ARC_DEG >= 360.0 else 0.0)
        fx, fy = heading_vector(base + sweep)
        return me.x + fx * SEARCH_AIM_PX, me.y + fy * SEARCH_AIM_PX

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

        if self._teamwork(me, enemy, ctx, tick):
            return

        if self.intent is Intent.BREACH:
            if self.breach.finished():
                self._stop_breach()
            else:
                self._heading, self._go = self.breach.move(me)
                return

        if self.intent is Intent.COVER and self._run_cover(me, enemy, ctx, dist, tick):
            return

        if self._orbit(me, enemy, ctx, dist, tick):
            return

        arrived = self.intent is Intent.FLANK and self._in_position(self._seen_from(me, enemy))
        if self.intent is Intent.FLANK:
            self._flank_t += tick
            if self._flank_t > FLANK_GIVEUP_S:
                self._flank_block_until = self._clock + FLANK_COOLDOWN_S
                self._hold = 0.0

        if self._hold <= 0.0 or arrived or (futile and self.intent in (Intent.ENGAGE, Intent.ADVANCE)):
            intent = self._choose(me, enemy, dist, engage, futile, focus, board)
            if intent is Intent.COVER and not self.cover.begin(me, enemy, ctx):
                self.cover.block(COVER_RETRY_S)
                intent = self._choose(me, enemy, dist, engage, futile, focus, board)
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

        # фланговый идёт в тыл через край строя, а не через центр
        detour = False
        if self.arch.role is Role.FLANKER and self.intent in (Intent.ADVANCE, Intent.ENGAGE, Intent.FLANK):
            point = self.flank.wing_point(me, enemy, ctx)
            if point is not None:
                goal, go, detour = point, 1.0, True

        front = self.arch.role in FRONT_ROLES
        outnumbered = board is not None and board.outnumbered
        # передовая не пятится от медленных
        if front and not outnumbered and go < 0.0 and enemy.spec.v_avg <= me.spec.v_avg * FRONT_SLOW_K:
            go = 0.0

        # исправление 5.5: останавливаемся, только если реально СБЛИЖАЕМСЯ с врагом
        closing = math.hypot(goal[0] - enemy.x, goal[1] - enemy.y) < dist - PX_PER_M
        if outnumbered and closing and go > 0.0 and dist <= me.spec.SHELL_RANGE_PX:
            go = 0.0                                      # в меньшинстве вперёд не лезем

        if self.intent in (Intent.ADVANCE, Intent.ENGAGE) and not detour and has_line(ctx, me, enemy):
            self._keep_px = max(engage * self.profile.keep_k,
                                me.spec.SHELL_RANGE_PX * self.profile.range_k)
            if go > 0.0 and closing and dist <= self._keep_px:
                go = 0.0

        want = bearing_deg(me.x, me.y, *goal)
        if go > 0.0:
            res = self._drive(me, ctx, goal, want)
            if res is None:                                   # начался прорыв
                return
            want, go = res
        elif go == 0.0 and self.intent in (Intent.ENGAGE, Intent.ADVANCE):
            want = bearing_deg(me.x, me.y, enemy.x, enemy.y)
            if self._try_breach(me, ctx, want, dist):
                return
            if me.spec.TURRET_ARC_DEG >= 360.0:
                face = enemy
                if front:                                     # лоб самому опасному
                    face = self._menace(me, ctx) or enemy
                want = best_hull_heading(me, face, bearing_deg(me.x, me.y, face.x, face.y))
        if go < 0.0 and Navigator.rear_blocked(me, ctx):
            go = 0.0
        self._heading, self._go = want, go