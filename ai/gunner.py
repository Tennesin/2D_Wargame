"""ai/gunner.py — огонь и выбор снаряда."""
from combat import compute_aim
from engine import shortest_angle_diff, bearing_deg, PX_PER_M
from vehicles import ammo_stats
from .intent import Intent
from .tactics.gunnery import shot_geometry, best_ammo, MIN_USEFUL_DAMAGE, NO_DAMAGE
from .team.hazards import friendly_fire_on, allies_near, ALLY_SPLASH_MARGIN_M

FIRE_GATE_DEG = 6.0          # башня дальше этого от цели: линию огня не проверяем
FIRE_TOLERANCE_DEG = 2.0
BREACH_AMMO_COS = 0.85       # средний угол при выборе снаряда против стены

class GunnerMixin:

    def _splash_banned(self, me, enemy, ctx):
        """Осколочные снаряды (ФГ, HESH), которыми нельзя бить врага: рядом с ним свой танк, а friendly_fire включён."""
        if not friendly_fire_on(ctx):
            return ()
        banned = []
        for kind in me.spec.ammo_kinds:
            radius = ammo_stats(me.spec, kind).aoe_radius_px
            if radius > 0.0 and allies_near(ctx, me, enemy.x, enemy.y,
                                            radius + ALLY_SPLASH_MARGIN_M * PX_PER_M):
                banned.append(kind)
        return tuple(banned)

    def _pick_ammo(self, me, enemy):
        """Выбор снаряда: по игроку (по реальной грани, углу и гусенице) либо по стене при прорыве.
        Смена идёт через select_ammo: прогресс перезарядки сохраняется пропорционально."""
        wall = self.breach.wall if self.intent is Intent.BREACH else None
        if wall is not None:
            kind = best_ammo(me, wall, None, BREACH_AMMO_COS, None)
        else:
            normal, cos_i, point = shot_geometry(me, enemy)
            kind = best_ammo(me, enemy, normal, cos_i, point, self._banned)
        if kind is not me.ammo:
            me.select_ammo(kind)

    def _gunnery(self, dt, me, enemy, ctx, aim_point):
        if self._notice_s > 0.0:
            self._notice_s -= dt
            self._react_left = None
            return False
        if me.fire_locked:
            self._react_left = None
            return False
        err = shortest_angle_diff(bearing_deg(me.x, me.y, *aim_point), me.turret_angle)
        breaching = self.intent is Intent.BREACH
        target = self.breach.wall if breaching else enemy

        min_frac = MIN_USEFUL_DAMAGE if breaching else NO_DAMAGE
        if abs(err) > FIRE_GATE_DEG:
            self._react_left = None
            return False
        if me.reload_left <= 0.0:
            self._pick_ammo(me, enemy)

        info = compute_aim(me, ctx.targets)
        res = info.result
        frac = 0.0 if res is None else max(res.damage_frac, info.min_frac)
        if not (info.target is target and res is not None and frac >= min_frac):
            self._react_left = None
            return False

        stats = me.round_stats()
        if (stats.aoe_radius_px > 0.0 and friendly_fire_on(ctx)
                and allies_near(ctx, me, *info.end, stats.aoe_radius_px + ALLY_SPLASH_MARGIN_M * PX_PER_M)):
            self._react_left = None
            return False

        if self._react_left is None:
            self._react_left = self.rng.uniform(*self.skill.reaction)
        self._react_left -= dt
        return (self._react_left <= 0.0 and abs(err) <= FIRE_TOLERANCE_DEG
                and me.reload_left <= 0.0)