"""ui/team_icons.py — процедурные значки отряда для плашки командного боя.
О танках и архетипах не знает: рисует по названию формы ("diamond", "triangle", "star"...)."""
import math
import pygame

SS = 4                       # рисуем в SS раз крупнее, затем smoothscale
MARGIN = 0.06                # поля вокруг фигуры (доли стороны)
OUTLINE = (20, 22, 26)
OUTLINE_W = 1
LINE_W = 1

FRAME_OFFSET = 0.1           # на сколько рамка отстоит от контура значка (в долях стороны фигуры)
FRAME_W = 2                  # толщина линии рамки, px итогового значка
FRAME_PAD = 5                # запас под рамку вокруг значка, px

def _chord(c):
    """Хорда ромба вдоль линии x + y = c (c = 1.0 соединяет середины двух противоположных сторон)."""
    return (((c + 0.5) / 2.0, (c - 0.5) / 2.0), ((c - 0.5) / 2.0, (c + 0.5) / 2.0))

def _mirror(line):
    """Та же линия, отражённая слева направо."""
    return tuple((1.0 - x, y) for x, y in line)

def _rays(xs, k=1.0):
    """Лучи от верхней (опорной) стороны треугольника к острому углу внизу."""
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
    "diamond_lines3": (_DIAMOND, (_chord(0.66), _chord(1.0), _chord(1.34))),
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

def _offset_polygon(pts, d):
    """Многоугольник, сдвинутый наружу на d."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sign = 1.0 if area > 0 else -1.0
    normals = []
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        normals.append((dy / ln * sign, -dx / ln * sign))        # наружная нормаль ребра
    out = []
    for i in range(n):
        n1, n2 = normals[i - 1], normals[i]
        k = d / (1.0 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((pts[i][0] + (n1[0] + n2[0]) * k, pts[i][1] + (n1[1] + n2[1]) * k))
    return out

def make_team_frame(shape, size, color):
    """Рамка в форме значка."""
    outline = _offset_polygon(SHAPES[shape][0], FRAME_OFFSET)
    full = size + 2 * FRAME_PAD
    big = pygame.Surface((full * SS, full * SS), pygame.SRCALPHA)
    k = 1.0 - 2.0 * MARGIN
    pts = [((FRAME_PAD + (MARGIN + k * x) * size) * SS,
            (FRAME_PAD + (MARGIN + k * y) * size) * SS) for x, y in outline]
    for col, width in ((OUTLINE, FRAME_W * SS + 2 * SS), (color, FRAME_W * SS)):   # тёмная подложка, затем цвет
        pygame.draw.polygon(big, col, pts, width)
        for p in pts:                                                              # круги закрывают щели в углах
            pygame.draw.circle(big, col, p, width // 2)
    return pygame.transform.smoothscale(big, (full, full))

CROSS_COLOR = (255, 20, 20)      # ярче красного значка союзников (230, 80, 70), чтобы не сливался
CROSS_DARK = (35, 0, 0)
CROSS_WHITE = (255, 255, 255)

def make_cross_overlay(size):
    """Толстый красный крест с тёмной и белой обводкой на прозрачном фоне size x size."""
    s = size * SS
    big = pygame.Surface((s, s), pygame.SRCALPHA)
    m = s * 0.12
    segs = (((m, m), (s - m, s - m)), ((s - m, m), (m, s - m)))
    core = max(2, round(s * 0.17))
    for color, width in ((CROSS_WHITE, core + 3 * SS), (CROSS_DARK, core + SS), (CROSS_COLOR, core)):
        for a, b in segs:
            pygame.draw.line(big, color, a, b, width)
            pygame.draw.circle(big, color, a, width // 2)
            pygame.draw.circle(big, color, b, width // 2)
    return pygame.transform.smoothscale(big, (size, size))

def make_dead_icon(shape, size, fill):
    """Значок формы shape (слегка прозрачный) с красным крестом поверх."""
    icon = make_team_icon(shape, size, fill, 150)
    icon.blit(make_cross_overlay(size), (0, 0))
    return icon

def make_arrow_icon(size, color=(235, 238, 242)):
    """Стрелка вправо для ленты гибели."""
    s = size * SS
    big = pygame.Surface((s, s), pygame.SRCALPHA)
    pts = [(.08, .38), (.55, .38), (.55, .16), (.95, .5), (.55, .84), (.55, .62), (.08, .62)]
    pts = [(x * s, y * s) for x, y in pts]
    pygame.draw.polygon(big, color, pts)
    pygame.draw.polygon(big, OUTLINE, pts, SS)
    return pygame.transform.smoothscale(big, (size, size))