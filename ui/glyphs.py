"""ui/glyphs.py — маленькие пиктограммы и «клавиши» вместо текстовых подсказок.
О танках и игре не знает: рисует по названию значка."""
import pygame

from engine import get_text, FONT_SIZE_LABEL
from .guide_blocks import KEY_FACE, KEY_EDGE, KEY_SHADOW
from .theme import TEXT_COLOR

SS = 4
GLYPH_COLOR = (235, 238, 242)
OUTLINE = (20, 22, 26)
KEY_H = 28
KEY_PAD = 9

def _outlined(big, thick):
    """Тёмная обводка по маске: значок читается на любом фоне."""
    shade = pygame.mask.from_surface(big).to_surface(setcolor=(*OUTLINE, 255), unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface(big.get_size(), pygame.SRCALPHA)
    for dx in (-thick, 0, thick):
        for dy in (-thick, 0, thick):
            if dx or dy:
                out.blit(shade, (dx, dy))
    out.blit(big, (0, 0))
    return out

def make_glyph(name, size, color=GLYPH_COLOR):
    """name: exit, results, eye, left, right, track, wall."""
    s = size * SS
    big = pygame.Surface((s, s), pygame.SRCALPHA)
    lw = max(2, round(s * 0.09))

    def P(x, y):
        return (x * s, y * s)

    def R(x, y, w, h):
        return pygame.Rect(round(x * s), round(y * s), round(w * s), round(h * s))

    if name == "exit":                       # дверь без правой стенки и стрелка наружу
        pygame.draw.lines(big, color, False, [P(.50, .12), P(.12, .12), P(.12, .88), P(.50, .88)], lw)
        pygame.draw.line(big, color, P(.36, .50), P(.80, .50), lw)
        pygame.draw.polygon(big, color, [P(.95, .50), P(.72, .28), P(.72, .72)])
    elif name == "results":                  # три столбика
        for i, h in enumerate((.35, .60, .88)):
            pygame.draw.rect(big, color, R(.12 + i * .29, .92 - h, .22, h))
    elif name == "eye":
        pygame.draw.ellipse(big, color, R(.05, .26, .90, .48), lw)
        pygame.draw.circle(big, color, P(.5, .5), round(.15 * s))
    elif name == "left":
        pygame.draw.polygon(big, color, [P(.72, .14), P(.24, .50), P(.72, .86)])
    elif name == "right":
        pygame.draw.polygon(big, color, [P(.28, .14), P(.76, .50), P(.28, .86)])
    elif name == "track":                    # две гусеницы
        for x0 in (.10, .60):
            rect = R(x0, .06, .30, .88)
            pygame.draw.rect(big, (96, 92, 84), rect, border_radius=round(.08 * s))
            for k in range(1, 6):
                y = .06 + .88 * k / 6
                pygame.draw.line(big, (170, 164, 150), P(x0 + .04, y), P(x0 + .26, y), max(2, round(.04 * s)))
    elif name == "wall":                     # кирпичная кладка
        pygame.draw.rect(big, (176, 176, 182), R(.06, .24, .88, .52))
        line = max(2, round(.04 * s))
        for y in (.41, .58):
            pygame.draw.line(big, (110, 110, 116), P(.06, y), P(.94, y), line)
        for y0, y1, xs in ((.24, .41, (.35, .65)), (.41, .58, (.20, .50, .80)), (.58, .76, (.35, .65))):
            for x in xs:
                pygame.draw.line(big, (110, 110, 116), P(x, y0), P(x, y1), line)
    else:
        raise ValueError(f"make_glyph: неизвестный значок {name!r}")

    return pygame.transform.smoothscale(_outlined(big, SS), (size, size))

def make_keycap(content, height=KEY_H):
    """Клавиша: content — строка ("Esc") или готовая поверхность (значок стрелки)."""
    inner = get_text(content, FONT_SIZE_LABEL, TEXT_COLOR) if isinstance(content, str) else content
    w = max(height, inner.get_width() + 2 * KEY_PAD)
    surf = pygame.Surface((w, height), pygame.SRCALPHA)
    face = pygame.Rect(0, 0, w, height - 3)
    pygame.draw.rect(surf, KEY_SHADOW, face.move(0, 3), border_radius=5)
    pygame.draw.rect(surf, KEY_FACE, face, border_radius=5)
    pygame.draw.rect(surf, KEY_EDGE, face, 1, border_radius=5)
    surf.blit(inner, inner.get_rect(center=face.center))
    return surf

def make_hint_row(parts, gap=8, pad=7):
    """Ряд значков на тёмной плашке. parts: поверхности; целое число — дополнительный пробел."""
    items = [p for p in parts if not isinstance(p, int)]
    extra = sum(p for p in parts if isinstance(p, int))
    h = max(p.get_height() for p in items) + 2 * pad
    w = sum(p.get_width() for p in items) + gap * (len(items) - 1) + extra + 2 * pad
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, (0, 0, 0, 140), surf.get_rect(), border_radius=8)
    x = pad
    for p in parts:
        if isinstance(p, int):
            x += p
            continue
        surf.blit(p, p.get_rect(midleft=(x, h // 2)))
        x += p.get_width() + gap
    return surf