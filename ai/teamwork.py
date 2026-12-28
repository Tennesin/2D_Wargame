"""ai/teamwork.py — командные приёмы: отход, прикрытие раненых, сжатие строя, заход в спину."""
import math

from engine import PX_PER_M, WORLD, VehicleKind, bearing_deg, shortest_angle_diff, clamp
from .intent import Intent
from .movement.navigator import Navigator
from .tactics.cover_planner import COVER_RETRY_S
from .tactics.gunnery import best_hull_heading, shot_fraction_now, NO_DAMAGE
from .tactics.positioning import has_line
from .team.roles import Role, BACK_ROLES, role_of
from .team.threat import reach_px, shield_factor

# --- перекрёстный огонь ---
SHOOTER_AIM_DEG = 40.0       # орудие врага смотрит примерно на меня
SHOOTER_RANGE_K = 0.95
CROSSFIRE_COUNT = 2
RETREAT_MIN_S = 2.5
RETREAT_MAX_S = 6.0
CROSSFIRE_COOLDOWN_S = 5.0
ESCAPE_M = 25.0

# --- раненые ---
WOUNDED_HP = {Role.ANCHOR: 0.25, Role.LINE: 0.40, Role.FLANKER: 0.35}
HEALTHIER_BY = 0.20          # прикрытие должно быть здоровее на эту долю
SHIELD_MAX_M = 50.0          # дальше этого за прикрытием не едем
SHIELD_BACK_M = 11.0

# --- меньшинство ---
REGROUP_START_M = 18.0
REGROUP_DONE_M = 10.0

# --- отход ---
ARRIVE_M = 4.0
REVERSE_MAX_M = 30.0         # ближе этого отходим задом, лбом к врагу
WORLD_MARGIN_M = 10.0
# --- огонь на отходе ---
RETREAT_TURN_W = 0.6         # штраф за доворот башни на 180°
RETREAT_FINISH_W = 0.3       # бонус за раненого врага
RETREAT_KEEP_W = 0.2         # бонус текущей цели, чтобы башня не металась

# --- кружение и ожидание ---
STAGE_M = 38.0               # на этом радиусе фланговый ждёт, пока цель отвлекут
STAGE_MAX_S = 8.0
ORBIT_RETRY_S = 4.0


def _inside(x, y):
    hw = WORLD.half_w_px - WORLD_MARGIN_M * PX_PER_M
    hh = WORLD.half_h_px - WORLD_MARGIN_M * PX_PER_M
    return clamp(x, -hw, hw), clamp(y, -hh, hh)


def _hp(t):
    return t.hp / t.max_hp if t.max_hp > 0 else 0.0


class TeamworkMixin:

    # ---------- оценка опасности ----------
    @staticmethod
    def _aim_off(foe, me):
        return abs(shortest_angle_diff(bearing_deg(foe.x, foe.y, me.x, me.y), foe.turret_angle))

    def _shooters(self, me, ctx):
        """Враги, которые могут выстрелить по мне прямо сейчас."""
        out = []
        for foe in ctx.fleet.enemies_of(me):
            if foe.kind is VehicleKind.SPG:
                continue
            if math.hypot(foe.x - me.x, foe.y - me.y) > reach_px(foe) * SHOOTER_RANGE_K:
                continue
            if self._aim_off(foe, me) > SHOOTER_AIM_DEG:
                continue
            if shield_factor(ctx, me, foe, me.x, me.y) < 1.0:
                continue                                  # закрыт камнем, стеной или союзником
            out.append(foe)
        return out

    def _menace(self, me, ctx, reach_k=1.0):
        """Самый опасный враг, который до меня достаёт, или None."""
        board = ctx.board
        best, best_score = None, 0.0
        for foe in ctx.fleet.enemies_of(me):
            if foe.kind is VehicleKind.SPG:
                continue
            if math.hypot(foe.x - me.x, foe.y - me.y) > reach_px(foe) * reach_k:
                continue
            score = 0.5 + (board.threat_of(foe) if board is not None else 0.0)
            if self._aim_off(foe, me) <= SHOOTER_AIM_DEG:
                score += 0.5
            if score > best_score:
                best, best_score = foe, score
        return best

    # ---------- отход ----------
    def _teamwork(self, me, enemy, ctx, tick):
        """True: идёт отход, команда выставлена, остальное решение пропускаем."""
        if me.stunned:
            return False
        why, spot = self._retreat_order(me, ctx, tick)
        if why and why != "crossfire" and self.intent is Intent.COVER:
            why = ""                                      # уже прячемся: не мешаем
        if not why:
            self._retreat_why = ""
            if self.intent is Intent.RETREAT:
                self.intent = Intent.ADVANCE
                self._hold = 0.0
                self.nav.invalidate()
            return False

        if self.intent is not Intent.RETREAT:
            if self.intent is Intent.BREACH:
                self._stop_breach()
            elif self.intent is Intent.COVER:
                self.cover.abort(COVER_RETRY_S)
            self.intent = Intent.RETREAT
            self.flank.reset()
            self.nav.invalidate()
        self._retreat_why = why
        self._move_back(me, enemy, ctx, spot, keep_front=why != "crossfire")
        return True

    def _retreat_order(self, me, ctx, tick):
        """(причина, точка) или ("", None)."""
        if self.arch.role is Role.FLANKER:
            spot = self._crossfire_spot(me, ctx, tick)
            if spot is not None:
                return "crossfire", spot
        board = ctx.board
        if board is None:
            return "", None
        spot = self._regroup_spot(me, board)
        if spot is not None:
            return "regroup", spot
        spot = self._shield_spot(me, ctx)
        if spot is not None:
            return "wounded", spot
        return "", None

    def _crossfire_spot(self, me, ctx, tick):
        active = self._retreat_why == "crossfire"
        if not active and self._clock < self._crossfire_until:
            return None
        shooters = self._shooters(me, ctx)
        if not active:
            if len(shooters) < CROSSFIRE_COUNT:
                return None
            self._retreat_t = 0.0
        else:
            self._retreat_t += tick
            calm = self._retreat_t >= RETREAT_MIN_S and len(shooters) < CROSSFIRE_COUNT
            if calm or self._retreat_t >= RETREAT_MAX_S:
                self._crossfire_until = self._clock + CROSSFIRE_COOLDOWN_S
                return None
        if shooters:
            self._retreat_pt = self._escape_point(me, ctx, shooters)
        return self._retreat_pt

    @staticmethod
    def _escape_point(me, ctx, shooters):
        """Прочь от стрелков, с уклоном в сторону своих."""
        vx = vy = 0.0
        for foe in shooters:
            dx, dy = me.x - foe.x, me.y - foe.y
            d = math.hypot(dx, dy) or 1.0
            vx, vy = vx + dx / d, vy + dy / d
        home = ctx.board.rally_point(me) if ctx.board is not None else None
        if home is not None:
            dx, dy = home[0] - me.x, home[1] - me.y
            d = math.hypot(dx, dy) or 1.0
            vx, vy = vx + 0.7 * dx / d, vy + 0.7 * dy / d
        ln = math.hypot(vx, vy) or 1.0
        step = ESCAPE_M * PX_PER_M
        return _inside(me.x + vx / ln * step, me.y + vy / ln * step)

    def _regroup_spot(self, me, board):
        point = board.regroup_point
        if point is None:
            return None
        limit = REGROUP_DONE_M if self._retreat_why == "regroup" else REGROUP_START_M
        far = math.hypot(point[0] - me.x, point[1] - me.y) > limit * PX_PER_M
        return point if far else None

    def _shield_spot(self, me, ctx):
        """Раненый уходит за спину здорового союзника."""
        limit = WOUNDED_HP.get(self.arch.role)
        if limit is None or _hp(me) >= limit:
            return None
        menace = self._menace(me, ctx, 1.15)
        if menace is None:
            return None
        reach = SHIELD_MAX_M * PX_PER_M
        healthy = [t for t in ctx.fleet.allies_of(me)
                   if role_of(t) not in BACK_ROLES and _hp(t) >= _hp(me) + HEALTHIER_BY
                   and math.hypot(t.x - me.x, t.y - me.y) <= reach]
        if not healthy:
            return None
        ally = min(healthy, key=lambda t: (t.x - me.x) ** 2 + (t.y - me.y) ** 2)
        dx, dy = ally.x - menace.x, ally.y - menace.y
        d = math.hypot(dx, dy) or 1.0
        back = SHIELD_BACK_M * PX_PER_M
        return _inside(ally.x + dx / d * back, ally.y + dy / d * back)

    def _move_back(self, me, enemy, ctx, spot, keep_front):
        face = self._menace(me, ctx, 1.15) or enemy
        to_face = bearing_deg(me.x, me.y, face.x, face.y)
        dist = math.hypot(spot[0] - me.x, spot[1] - me.y)
        if dist < ARRIVE_M * PX_PER_M:                    # на месте: лбом к угрозе
            if me.spec.TURRET_ARC_DEG >= 360.0:
                to_face = best_hull_heading(me, face, to_face)
            self._heading, self._go = to_face, 0.0
            return
        want = bearing_deg(me.x, me.y, *spot)
        heading, go = self.nav.drive_to(me, ctx, spot, want, no_breach=True)
        if (keep_front and go > 0.0 and dist < REVERSE_MAX_M * PX_PER_M
                and abs(shortest_angle_diff(heading, to_face)) > 110.0
                and not Navigator.rear_blocked(me, ctx)):
            heading, go = (heading + 180.0) % 360.0, -go  # задним ходом
        self._heading, self._go = heading, go

    # ---------- огонь на отходе ----------
    @staticmethod
    def _shot_score(me, foe, ctx):
        """Насколько выгодно стрелять по foe прямо сейчас. None: стрелять бессмысленно."""
        if math.hypot(foe.x - me.x, foe.y - me.y) > me.spec.SHELL_RANGE_PX:
            return None
        if not has_line(ctx, me, foe):
            return None
        frac = shot_fraction_now(me, foe)
        if frac < NO_DAMAGE:
            return None
        off = abs(shortest_angle_diff(bearing_deg(me.x, me.y, foe.x, foe.y), me.turret_angle))
        return frac - RETREAT_TURN_W * off / 180.0 + RETREAT_FINISH_W * (1.0 - _hp(foe))

    def _update_retreat_fire(self, me, ctx):
        """Выбирает цель для огня, пока башенная машина отходит."""
        if self.intent is not Intent.RETREAT or me.spec.TURRET_ARC_DEG < 360.0:
            self._fire_foe = None
            return
        best, best_score = None, None
        for foe in ctx.fleet.enemies_of(me):
            score = self._shot_score(me, foe, ctx)
            if score is None:
                continue
            if foe is self._fire_foe:
                score += RETREAT_KEEP_W
            if best_score is None or score > best_score:
                best, best_score = foe, score
        if best is not self._fire_foe:
            self._react_left = None              # новая цель: задержка реакции заново
        self._fire_foe = best

    def _fire_target(self, enemy):
        """По кому стрелять: на отходе по удобной цели, иначе по основной."""
        foe = self._fire_foe
        if self.intent is Intent.RETREAT and foe is not None and foe.alive:
            return foe
        return enemy

    # ---------- кружение и заход в спину ----------
    def _should_wait(self, me, enemy, ctx, dist):
        """Фронт уже рядом с целью, но она ещё не отвлечена: фланговый выжидает."""
        board = ctx.board
        if board is None or self._stage_t >= STAGE_MAX_S or role_of(enemy) in BACK_ROLES:
            return False
        stage = STAGE_M * PX_PER_M
        if not 0.7 * stage <= dist <= 1.3 * stage:
            return False
        return board.front_engaged(me, enemy) and not board.pinned(me, enemy)

    def _orbit(self, me, enemy, ctx, dist, tick):
        """True: фланговый кружит (вокруг жертвы или в ожидании)."""
        if self.arch.role is not Role.FLANKER or self.intent in (Intent.COVER, Intent.BREACH):
            return False
        orbiting = self.intent is Intent.ORBIT
        radius = None
        if self._clock >= self._orbit_block_until:
            if self._should_wait(me, enemy, ctx, dist):
                self._stage_t += tick
                radius = STAGE_M * PX_PER_M
            elif has_line(ctx, me, enemy) and self.flank.can_orbit(me, enemy, dist, orbiting):
                radius = self.flank.orbit_radius(me, enemy)

        heading = None
        if radius is not None:
            if not orbiting:
                self.flank.start(me, enemy)
            heading = self.flank.step(me, enemy, ctx, radius)
            if heading is None:
                self._orbit_block_until = self._clock + ORBIT_RETRY_S

        if heading is None:
            if orbiting:
                self.intent = Intent.ADVANCE
                self._hold = 0.0
                self.nav.invalidate()
            return False
        self.intent = Intent.ORBIT
        self._heading, self._go = heading, 1.0
        return True