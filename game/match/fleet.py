"""game/match/fleet.py — вся техника на карте: игрок и боты."""

from engine import obb_distance_to_point

class Fleet:
    def __init__(self, player):
        self.player = player                # управляемая человеком машина
        self.bots = []                      # список ai.Bot: все машины под управлением ИИ
        self.on_destroyed = None            # колбэк(танк): бот уничтожен (для статистики)
        self.on_removed = None

    @property
    def vehicles(self):
        """Сначала боты, потом игрок (игрок рисуется сверху)."""
        return tuple(b.tank for b in self.bots) + (self.player,)

    # ---------- отношения «свой / чужой» ----------
    def allies_of(self, v):
        """Живые машины команды v, кроме неё самой."""
        team = v.team
        return [t for t in self.vehicles if t is not v and t.alive and t.team is team]

    def enemies_of(self, v):
        """Живые машины другой команды."""
        team = v.team
        return [t for t in self.vehicles if t.alive and t.team is not team]

    def team_vehicles(self, team):
        """Все живые машины команды."""
        return [t for t in self.vehicles if t.alive and t.team is team]

    def allied_bots(self, v):
        """Живые Bot (машина + мозг) команды v, кроме самой v."""
        team = v.team
        return [b for b in self.bots if b.tank is not v and b.tank.alive and b.tank.team is team]

    def remove_dead(self):
        """Убирает уничтоженных ботов."""
        dead = [b for b in self.bots if not b.tank.alive]
        if not dead:
            return 0
        self.bots = [b for b in self.bots if b.tank.alive]
        if self.on_destroyed is not None:
            for b in dead:
                self.on_destroyed(b.tank)
        if self.on_removed is not None:
            self.on_removed(dead)
        return len(dead)

    def obbs_near(self, me, radius):
        """Прямоугольники чужой техники рядом с me: это препятствия для me."""
        result = []
        for t in self.vehicles:
            if t is me or not t.alive:
                continue
            reach = radius + t.reach_px()
            dx, dy = t.x - me.x, t.y - me.y
            if dx * dx + dy * dy <= reach * reach:
                result.extend(t.footprint_at(t.x, t.y, t.hull_angle))
        return result

    def blocks_obb(self, obb):
        """Задевает ли прямоугольник хоть одну живую машину (для SpawnFinder и WallEditor)."""
        return any(t.hits_obb(obb) for t in self.vehicles if t.alive)

    def raycast(self, x0, y0, x1, y1, ignore=None, visible=None):
        """Источник для TargetSet."""
        team = getattr(ignore, "team", None)
        best = None
        for t in self.vehicles:
            if not t.alive or t is ignore or (team is not None and t.team == team):
                continue
            if visible is not None and not visible(t):
                continue
            res = t.raycast(x0, y0, x1, y1)
            if res is not None and (best is None or res[1] < best[1]):
                best = res
        return best

    def in_circle(self, x, y, r, ignore=None):
        """Живая техника, чей корпус задевает круг: [(машина, расстояние), ...].
        ignore — стрелок: его самого и его команду взрыв не задевает."""
        team = getattr(ignore, "team", None)
        result = []
        for t in self.vehicles:
            if not t.alive or t is ignore or (team is not None and t.team == team):
                continue
            d = obb_distance_to_point(t.hull_obb(), x, y)
            if d < r:
                result.append((t, d))
        return result