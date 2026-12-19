"""world/vision.py — геометрия обзора: какие преграды закрывают взгляд, видна ли цель и какую область
видит наблюдатель. Без pygame. Преградами считаются камни и живые стены (так же, как для снарядов)."""
import math

from engine import TAU, obb_corners, obb_distance_to_point

FAN_RAYS = 96             # лучей в веере обзора
REVEAL_PX = 60.0          # луч заходит за преграду на столько px: сама стена или край камня остаются видимыми

def blockers_near(terrain, walls, x, y, radius):
    """Преграды в круге (x, y, radius): [(объект, x, y, радиус описанной окружности), ...].
    Собирается один раз на наблюдателя, дальше по нему проверяются все цели и лучи."""
    out = []
    for p in terrain.patches_near(x, y, radius):
        if p.kind.blocks_shells:
            out.append((p, p.x, p.y, p.r_max))
    for w in walls.near_walls(x, y, radius):
        if w.alive:
            out.append((w, w.x, w.y, w.radius_px))
    return out

def first_hit(blockers, x0, y0, x1, y1):
    """Доля пути 0..1 до первой преграды на отрезке. 1.0: путь свободен."""
    dx, dy = x1 - x0, y1 - y0
    ln2 = dx * dx + dy * dy
    if ln2 < 1e-9:
        return 1.0
    best = 1.0
    for obj, bx, by, br in blockers:
        t = ((bx - x0) * dx + (by - y0) * dy) / ln2          # ближайшая к центру преграды точка отрезка
        t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
        qx, qy = x0 + dx * t - bx, y0 + dy * t - by
        if qx * qx + qy * qy > br * br:
            continue                                         # описанный круг не задет: точная проверка не нужна
        res = obj.segment_hit(x0, y0, x1, y1)
        if res is not None and res[0] < best:
            best = res[0]
    return best

def ray_clear(blockers, x0, y0, x1, y1):
    return first_hit(blockers, x0, y0, x1, y1) >= 1.0

def can_see(blockers, vx, vy, radius, target):
    """Видит ли наблюдатель в точке (vx, vy) технику target: хотя бы край корпуса в радиусе обзора
    и хотя бы одна из пяти проб (центр и четыре угла корпуса) не закрыта преградой."""
    obb = target.hull_obb()
    if obb_distance_to_point(obb, vx, vy) > radius:
        return False
    if ray_clear(blockers, vx, vy, obb[0], obb[1]):
        return True
    return any(ray_clear(blockers, vx, vy, px, py) for px, py in obb_corners(obb))

def view_polygon(blockers, x, y, radius, rays=FAN_RAYS):
    """Многоугольник обзора: по каждому из rays направлений луч идёт до радиуса или до первой преграды.
    Возвращает [(x, y), ...] в мировых px."""
    pts = []
    for i in range(rays):
        a = TAU * i / rays
        ex, ey = x + math.cos(a) * radius, y + math.sin(a) * radius
        t = first_hit(blockers, x, y, ex, ey)
        if t < 1.0:
            t = min(1.0, t + REVEAL_PX / radius)
        pts.append((x + (ex - x) * t, y + (ey - y) * t))
    return pts