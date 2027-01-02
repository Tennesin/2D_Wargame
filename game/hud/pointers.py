"""game/hud/pointers.py — общая геометрия указателей: проекция на рамку экрана и треугольник."""
import math
import pygame

from engine import clamp
from ui.damage_feed import occupied_corner
from ui.upgrade_bar import right_zone

CLEARANCE = 12          # зазор до интерфейса, px
_map_zone = pygame.Rect(0, 0, 0, 0)     # где сейчас мини-карта

def set_map_zone(rect):
    _map_zone.update(rect)

def avoid_map(width, px, py, size, inset):
    """Сдвигает точку на рамке экрана из-под мини-карты: по правой кромке вниз, по верхней влево."""
    pad = size + CLEARANCE
    zone = _map_zone.inflate(2 * pad, 2 * pad)
    if _map_zone.w == 0 or not zone.collidepoint(px, py):
        return px, py
    if px >= width - inset - 1.0:
        return px, zone.bottom
    return zone.left, py

def edge_point(width, height, sx, sy, inset, top=None):
    """Точка на рамке экрана (с отступом inset), в которую упирается луч от центра экрана к (sx, sy)"""
    top = inset if top is None else max(inset, top)
    cx, cy = width / 2.0, height / 2.0
    hx = max(1.0, cx - inset)
    dx, dy = sx - cx, sy - cy
    if not dx and not dy:
        dx = 1.0
    hy = max(1.0, cy - (top if dy < 0 else inset))
    kx = hx / abs(dx) if dx else float("inf")
    ky = hy / abs(dy) if dy else float("inf")
    k = min(kx, ky)
    return cx + dx * k, cy + dy * k, math.atan2(dy, dx)

def draw_triangle(screen, x, y, ang, size, fill, outline, width=2):
    """Равнобедренный треугольник с остриём в направлении ang (радианы, экранные оси)."""
    ux, uy = math.cos(ang), math.sin(ang)
    vx, vy = -uy, ux
    tip = (x + ux * size, y + uy * size)
    b1 = (x - ux * size * 0.6 + vx * size * 0.7, y - uy * size * 0.6 + vy * size * 0.7)
    b2 = (x - ux * size * 0.6 - vx * size * 0.7, y - uy * size * 0.6 - vy * size * 0.7)
    pygame.draw.polygon(screen, fill, (tip, b1, b2))
    pygame.draw.polygon(screen, outline, (tip, b1, b2), width)

def marker_lift_px(tank, zoom):
    """На сколько экранных px выше центра техники стоит её указатель."""
    return (tank.spec.COLLISION_HALF_L_PX + 60.0) * zoom + 10.0

def avoid_interface(w, h, px, py, size, inset):
    """Точку px, py на рамке экрана (отступ inset), занятую интерфейсом, сдвигает вдоль рамки."""
    pad = size + CLEARANCE

    right, top = occupied_corner(h)
    if px < right + pad and py > top - pad:
        free_y = max(inset, top - pad)                      # куда подняться вдоль левой стороны
        free_x = min(w - inset, right + pad)                # куда уехать вдоль нижней стороны
        on_left = px <= inset + 1.0
        on_bottom = py >= h - inset - 1.0
        if on_left and on_bottom:                           # угол: идём туда, где короче
            if py - free_y <= free_x - px:
                py = free_y
            else:
                px = free_x
        elif on_left:
            py = free_y
        elif on_bottom:
            px = free_x

    zone = right_zone((w, h))
    in_x = px > zone.left - pad
    in_y = zone.top - pad < py < zone.bottom + pad
    if in_x and in_y:
        if py >= h - inset - 1.0:                    # на нижней кромке: уезжаем влево от панели
            px = max(inset, zone.left - pad)
        elif px >= w - inset - 1.0:                  # на правой кромке: поднимаемся выше панели
            py = max(inset, zone.top - pad)
    return avoid_map(w, px, py, size, inset)