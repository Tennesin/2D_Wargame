"""world/vision.py — геометрия обзора: какие преграды закрывают взгляд, видна ли цель и какую область
видит наблюдатель. Без pygame. Преградами считаются камни и живые стены (так же, как для снарядов)."""
import math
from bisect import bisect_right

from engine import TAU, obb_corners, obb_distance_to_point

FAN_RAYS = 120            # равномерных лучей в веере
MAX_FAN_RAYS = 480        # потолок с лучами на вершины преград (защита от тяжёлых карт)
VERTEX_EPS = 0.0004       # рад: луч чуть левее и чуть правее вершины
REVEAL_PX = 60.0

def blockers_near(terrain, walls, x, y, radius):
    """Преграды в круге (x, y, radius): [(объект, x, y, радиус описанной окружности), ...]."""
    out = []
    for p in terrain.patches_near(x, y, radius):
        if p.kind.blocks_shells:
            out.append((p, p.x, p.y, p.r_max))
    for w in walls.near_walls(x, y, radius):
        if w.alive:
            out.append((w, w.x, w.y, w.radius_px))
    return out

def _first(blockers, x0, y0, x1, y1):
    """(доля пути 0..1 до первой преграды, сама преграда). (1.0, None): путь свободен."""
    dx, dy = x1 - x0, y1 - y0
    ln2 = dx * dx + dy * dy
    if ln2 < 1e-9:
        return 1.0, None
    best, best_obj = 1.0, None
    for obj, bx, by, br in blockers:
        t = ((bx - x0) * dx + (by - y0) * dy) / ln2
        t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
        qx, qy = x0 + dx * t - bx, y0 + dy * t - by
        if qx * qx + qy * qy > br * br:
            continue
        res = obj.segment_hit(x0, y0, x1, y1)
        if res is not None and res[0] < best:
            best, best_obj = res[0], obj
    return best, best_obj

def first_hit(blockers, x0, y0, x1, y1):
    """Доля пути 0..1 до первой преграды на отрезке. 1.0: путь свободен."""
    return _first(blockers, x0, y0, x1, y1)[0]

def ray_clear(blockers, x0, y0, x1, y1):
    return first_hit(blockers, x0, y0, x1, y1) >= 1.0

def can_see(blockers, vx, vy, radius, target):
    """Видит ли наблюдатель в точке (vx, vy) технику target."""
    obb = target.hull_obb()
    if obb_distance_to_point(obb, vx, vy) > radius:
        return False
    if ray_clear(blockers, vx, vy, obb[0], obb[1]):
        return True
    return any(ray_clear(blockers, vx, vy, px, py) for px, py in obb_corners(obb))

def blocker_points(obj):
    """Контур преграды (мировые px): у камня его вершины, у стены четыре угла."""
    pts = getattr(obj, "pts", None)
    return pts if pts is not None else obb_corners(obj.obb())

class ViewFan:
    """Веер обзора: лучи по возрастанию угла и дальность каждого."""
    __slots__ = ("x", "y", "radius", "angles", "dists", "points", "seen")

    def __init__(self, x, y, radius, angles, dists, seen=()):
        self.x, self.y, self.radius = x, y, radius
        self.angles, self.dists = angles, dists
        self.seen = seen
        self.points = [(x + math.cos(a) * d, y + math.sin(a) * d) for a, d in zip(angles, dists)]

    def contains(self, px, py):
        """Лежит ли точка внутри веера (по хорде между двумя соседними лучами)."""
        dx, dy = px - self.x, py - self.y
        d = math.hypot(dx, dy)
        if d > self.radius:
            return False
        if d < 1.0:
            return True
        a = math.atan2(dy, dx) % TAU
        angles, dists = self.angles, self.dists
        n = len(angles)
        i = bisect_right(angles, a)
        if i == 0:
            a1, d1, a2, d2 = angles[-1] - TAU, dists[-1], angles[0], dists[0]
        elif i == n:
            a1, d1, a2, d2 = angles[-1], dists[-1], angles[0] + TAU, dists[0]
        else:
            a1, d1, a2, d2 = angles[i - 1], dists[i - 1], angles[i], dists[i]
        span, t1, t2 = a2 - a1, a - a1, a2 - a
        denom = d1 * math.sin(t2) + d2 * math.sin(t1)
        if span < 1e-9 or denom < 1e-9:
            return d <= max(d1, d2)
        return d <= d1 * d2 * math.sin(span) / denom

def build_fan(blockers, x, y, radius, rays=FAN_RAYS, max_rays=MAX_FAN_RAYS, reveal_px=REVEAL_PX):
    """Веер обзора из точки (x, y)."""
    angles = [TAU * i / rays for i in range(rays)]
    budget = max_rays - rays
    near = []
    for item in blockers:
        d2 = (item[1] - x) ** 2 + (item[2] - y) ** 2
        if d2 <= (radius + item[3]) ** 2:
            near.append((d2, item))
    near.sort(key=lambda p: p[0])
    r2 = radius * radius
    for _, (obj, _bx, _by, _br) in near:
        if budget < 2:
            break
        for vx, vy in blocker_points(obj):
            dx, dy = vx - x, vy - y
            if dx * dx + dy * dy > r2:
                continue
            a = math.atan2(dy, dx)
            angles.append((a - VERTEX_EPS) % TAU)
            angles.append((a + VERTEX_EPS) % TAU)
            budget -= 2
            if budget < 2:
                break
    angles.sort()
    dists, seen = [], {}
    for a in angles:
        ex, ey = x + math.cos(a) * radius, y + math.sin(a) * radius
        t, obj = _first(blockers, x, y, ex, ey)
        if obj is not None:
            seen[id(obj)] = obj
        if t < 1.0:
            t = min(1.0, t + reveal_px / radius)
        dists.append(t * radius)
    return ViewFan(x, y, radius, angles, dists, list(seen.values()))

def view_polygon(blockers, x, y, radius, rays=FAN_RAYS):
    """Многоугольник обзора (мировые px). Нужен отладке; игра использует build_fan."""
    return build_fan(blockers, x, y, radius, rays).points