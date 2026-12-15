"""ui/team_icons.py — процедурные значки отряда для плашки командного боя.
О танках и архетипах не знает: рисует по названию формы ("diamond", "triangle", "star"...)."""
import math

import pygame

SS = 4                       # рисуем в SS раз крупнее, затем smoothscale
MARGIN = 0.06                # поля вокруг фигуры (доли стороны)
OUTLINE = (20, 22, 26)
OUTLINE_W = 1.5              # толщина контура, px итогового значка
LINE_W = 2                   # толщина внутренних линий, px итогового значка

def _chord(c):
    """Хорда ромба вдоль линии x + y = c (c = 1.0 соединяет середины двух противоположных сторон)."""
    return (((c + 0.5) / 2.0, (c - 0.5) / 2.0), ((c - 0.5) / 2.0, (c + 0.5) / 2.0))

def _mirror(line):
    """Та же линия, отражённая слева направо."""
    return tuple((1.0 - x, y) for x, y in line)

def _rays(xs, k=0.62):
    """Лучи от верхней (опорной) стороны треугольника к острому углу внизу; обрываются на доле k пути."""
    return tuple(((x, 0.05), (x + (0.5 - x) * k, 0.05 + 0.9 * k)) for x in xs)

def _star():
    """Шестиконечная звезда (гексаграмма): внутренний радиус = внешний / корень из 3."""
    pts = []
    for i in range(12):
        r = 0.5 if i % 2 == 0 else 0.5 / math.sqrt(3.0)
        a = math.radians(-90.0 + 30.0 * i)
        pts.append((0.5 + r * math.cos(a), 0.5 + r * math.sin(a)))
    return tuple(pts)

_DIAMOND = ((0.5, 0.0), (1.0, 0.5), (0.5, 1.0), (0.0, 0.5))
_TRIANGLE = ((0.0, 0.05), (1.0, 0.05), (0.5, 0.95))        # остриё смотрит вниз
_SQUARE = ((0.12, 0.12), (0.88, 0.12), (0.88, 0.88), (0.12, 0.88))

# форма -> (контур, внутренние линии), всё в долях стороны значка
SHAPES = {
    "diamond":        (_DIAMOND, ()),
    "diamond_line":   (_DIAMOND, (_chord(1.0),)),
    "diamond_lines3": (_DIAMOND, (_chord(0.72), _chord(1.0), _chord(1.28))),
    "diamond_x":      (_DIAMOND, (_chord(1.0), _mirror(_chord(1.0)))),
    "triangle":       (_TRIANGLE, ()),
    "triangle_rays":  (_TRIANGLE, _rays((0.28, 0.5, 0.72))),
    "square":         (_SQUARE, ()),
    "star":           (_star(), ()),
}

def make_team_icon(shape, size, fill, alpha=255):
    """Готовая поверхность size x size. alpha < 255: значок выбывшей техники (затухший)."""
    outline, lines = SHAPES[shape]
    side = size * SS
    big = pygame.Surface((side, side), pygame.SRCALPHA)

    def pt(p):
        k = 1.0 - 2.0 * MARGIN
        return (MARGIN + k * p[0]) * side, (MARGIN + k * p[1]) * side

    pts = [pt(p) for p in outline]
    pygame.draw.polygon(big, fill, pts)
    for a, b in lines:
        pygame.draw.line(big, OUTLINE, pt(a), pt(b), LINE_W * SS)
    pygame.draw.polygon(big, OUTLINE, pts, round(OUTLINE_W * SS))   # контур поверх концов линий

    icon = pygame.transform.smoothscale(big, (size, size))
    if alpha < 255:
        icon.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return icon