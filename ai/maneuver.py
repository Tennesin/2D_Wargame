"""ai/maneuver.py — манёвры: уклонение, прорыв, укрытие, фланг, огневая позиция."""
import math

from engine import shortest_angle_diff, clamp, PX_PER_M, heading_vector, bearing_deg
from .intent import Intent
from .team.roles import BACK_ROLES
from .tactics.cover_planner import COVER_RETRY_S
from .tactics.gunnery import shot_fraction_now, NO_DAMAGE
from .tactics.positioning import has_line

ORBIT_STEP_DEG = 40.0        # шаг точки по орбите вокруг цели
FUTILE_REACT_S = 0.6         # столько секунд «бить нечем», прежде чем реагировать
STANDOFF_NEAR_K = 0.75
STANDOFF_FAR_K = 1.10
STANDOFF_ARRIVE_M = 3.0

class ManeuverMixin:

    def _evade(self, me, ctx):
        """Бот внутри зоны летящего снаряда САУ: бросаем всё и едем к ближайшей точке за кромкой.
        True: команда выставлена, остальное решение пропускаем."""
        board = ctx.hazards
        if board is None or me.stunned:
            return False
        exit_pt = board.escape_point(me)
        if exit_pt is None:
            return False
        if self.intent is Intent.BREACH:
            self._stop_breach()
        elif self.intent is Intent.COVER:
            self.cover.abort(COVER_RETRY_S)
            self.intent = Intent.ADVANCE
        self._hold = 0.0                                          # вышли из зоны: намерение выберем заново
        want = bearing_deg(me.x, me.y, *exit_pt)
        heading, go = self.nav.drive_to(me, ctx, exit_pt, want, no_breach=True)
        self._heading, self._go = (want, 1.0) if go == 0.0 else (heading, go)   # нет пути: едем напрямик
        return True

    def _drive(self, me, ctx, goal, want):
        """Езда к цели по пути A*. None: началось прорыв стены."""
        return self.nav.drive_to(me, ctx, goal, want,
                                 on_wall=lambda wall: self._breach_via_path(me, ctx, wall))

    def _breach_via_path(self, me, ctx, wall):
        if self.breach.begin_from_path(me, ctx, wall):
            self._enter_breach(me)
            return True
        return False

    def _try_breach(self, me, ctx, bearing, look_px):
        if self.breach.begin_ahead(me, ctx, bearing, look_px):
            self._enter_breach(me)
            return True
        return False

    def _enter_breach(self, me):
        self.intent = Intent.BREACH
        self._hold = 0.0
        self._heading, self._go = self.breach.move(me)

    def _stop_breach(self):
        self.breach.stop()
        self.intent = Intent.ADVANCE
        self._hold = 0.0
        self.nav.invalidate()                                     # стены уже нет: путь строим заново

    def _run_cover(self, me, enemy, ctx, dist, tick):
        """Шаг укрытия. True: прячемся дальше. False: вышли, намерение сброшено на ADVANCE."""
        self.cover.heading, self.cover.go = self._heading, self._go   # на случай, если step не выставит команду
        if self.cover.step(me, enemy, ctx, dist, tick):
            self._heading, self._go = self.cover.heading, self.cover.go
            return True
        self.intent = Intent.ADVANCE
        self._hold = 0.0
        return False

    # ---------- фланг и позиция ----------
    @staticmethod
    def _nearer_flank(me, enemy):
        """Какой борт врага ближе ко мне: +1 правый, -1 левый (как в flank_point)."""
        fx, fy = heading_vector(enemy.hull_angle)
        rx, ry = -fy, fx
        return 1 if (me.x - enemy.x) * rx + (me.y - enemy.y) * ry >= 0.0 else -1

    def _pick_flank_side(self, me, enemy, ctx):
        """Ближний борт, но если по нему уже кто-то обходит, берём противоположный."""
        near = self._nearer_flank(me, enemy)
        load = 0
        for b in ctx.fleet.allied_bots(me):
            brain = b.brain
            if brain is not self and getattr(brain, "intent", None) is Intent.FLANK:
                load += brain._flank_side
        return -near if near * load >= 1 else near

    def _aspect_goal(self, me, enemy, dist_px):
        """Путевая точка на орбите вокруг цели: на пути от моего текущего угла к желаемому.
        Едем по спирали, а не напрямую, чтобы не проезжать через лоб цели."""
        fx, fy = heading_vector(enemy.hull_angle)
        rx, ry = -fy, fx                                          # вправо от корпуса цели
        dx, dy = me.x - enemy.x, me.y - enemy.y
        theta = math.degrees(math.atan2(dx * rx + dy * ry, dx * fx + dy * fy))   # со знаком: + справа
        goal = self._flank_side * self.arch.aspect_deg
        diff = shortest_angle_diff(goal, theta)
        if abs(diff) > 150.0:                                     # почти противоположная сторона: берём свою
            diff = math.copysign(abs(diff), self._flank_side)
        step = clamp(diff, -ORBIT_STEP_DEG, ORBIT_STEP_DEG)
        t = math.radians(theta + step)
        c, s = math.cos(t), math.sin(t)
        return (enemy.x + (fx * c + rx * s) * dist_px,
                enemy.y + (fy * c + ry * s) * dist_px)

    def _update_futile(self, me, enemy, dist, tick):
        """True, если из текущей позиции урон «гарантированно» меньше NO_DAMAGE уже FUTILE_REACT_S секунд."""
        if dist > me.spec.SHELL_RANGE_PX:
            self._futile_t = 0.0
            return False
        if shot_fraction_now(me, enemy) < NO_DAMAGE:
            self._futile_t += tick
        else:
            self._futile_t = 0.0
        return self._futile_t >= FUTILE_REACT_S

    def _standoff(self, me, enemy, ctx, dist, engage, goal, go):
        """Дальнобойный держит дистанцию и ищет позицию с чистой линией огня. Поддержка не выезжает вперёд строя."""
        foe = (enemy.x, enemy.y)
        back = self.arch.role in BACK_ROLES
        board = ctx.board
        limit = board.support_limit(me) if (back and board is not None) else None
        ahead = limit is not None and board.depth(me.x, me.y) > limit  # уже стою впереди передовой
        if has_line(ctx, me, enemy) and dist <= engage * STANDOFF_FAR_K and not ahead:
            return foe, (-1.0 if dist < engage * STANDOFF_NEAR_K else 0.0)
        slot = board.slot(self) if board is not None else None
        aspect = self._flank_side * self.arch.aspect_deg if self.intent is Intent.FLANK else None
        spot = self.firepos.get(me, enemy, ctx, engage, slot_deg=slot, aspect_deg=aspect, back_only=back)
        if spot is None:
            return self._fall_back(me, enemy, board, engage, goal, go) if back else (goal, go)
        if math.hypot(spot[0] - me.x, spot[1] - me.y) < STANDOFF_ARRIVE_M * PX_PER_M:
            return foe, 0.0
        return spot, 1.0

    def _fall_back(self, me, enemy, board, engage, goal, go):
        """Позиции нет: поддержка отходит к своим, а не едет на врага. Своих нет: отходим на желаемую дистанцию."""
        home = board.rally_point(me) if board is not None else None
        if home is None:
            dx, dy = me.x - enemy.x, me.y - enemy.y
            d = math.hypot(dx, dy) or 1.0
            home = (enemy.x + dx / d * engage, enemy.y + dy / d * engage)
        if math.hypot(home[0] - me.x, home[1] - me.y) < STANDOFF_ARRIVE_M * PX_PER_M:
            return (enemy.x, enemy.y), 0.0  # дома: стоим лицом к врагу
        return home, 1.0