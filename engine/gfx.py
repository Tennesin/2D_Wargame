"""engine/gfx.py — общие помощники рисования: шрифты, кэш текста, прозрачный буфер."""
import pygame
import math

from .cache import LRUCache

FONT_NAME = "arial"          # SysFont; на Windows поддерживает кириллицу
FONT_SIZE_TITLE = 22
FONT_SIZE_HEADER = 18
FONT_SIZE_LABEL = 16

_font_cache = {}
_text_cache = LRUCache(512)

def get_font(size, name=FONT_NAME):
    """Общий кэш шрифтов, чтобы не создавать Font на каждый кадр."""
    key = (name, size)
    font = _font_cache.get(key)
    if font is None:
        font = pygame.font.SysFont(name, size)
        _font_cache[key] = font
    return font

def get_text(text, size, color):
    """Готовая поверхность с текстом. Кэшируется по (текст, размер, цвет).
    Полученную поверхность нельзя менять: она общая. color должен быть кортежем."""
    key = (text, size, color)
    surf = _text_cache.get(key)
    if surf is None:
        surf = get_font(size).render(text, True, color)
        _text_cache.put(key, surf)
    return surf


_wrap_cache = LRUCache(1024)

def wrap_text(font, text, max_width):
    """Разбивает текст на строки по словам так, чтобы каждая влезала в max_width.
    Результат кэшируется (шрифты живут весь процесс, поэтому id(font) безопасен)."""
    key = (id(font), text, max_width)
    cached = _wrap_cache.get(key)
    if cached is not None:
        return list(cached)                # копия: вызывающий код может менять свой список
    lines = []
    line = ""
    for word in text.split(" "):
        candidate = f"{line} {word}".strip()
        if font.size(candidate)[0] > max_width and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    _wrap_cache.put(key, tuple(lines))
    return lines

class AlphaLayer:
    """Один переиспользуемый прозрачный буфер для полупрозрачных фигур.
    begin(size) возвращает ЧИСТУЮ поверхность нужного размера; нарисуй на ней и сделай screen.blit(...).
    Новая поверхность в память не выделяется, пока размер не превысил прежний максимум."""

    def __init__(self):
        self._buf = None

    def begin(self, size):
        w, h = size
        buf = self._buf
        if buf is None or buf.get_width() < w or buf.get_height() < h:
            bw = w if buf is None else max(w, buf.get_width())
            bh = h if buf is None else max(h, buf.get_height())
            bw, bh = (bw + 63) // 64 * 64, (bh + 63) // 64 * 64   # запас, чтобы не пересоздавать каждый кадр
            buf = self._buf = pygame.Surface((bw, bh), pygame.SRCALPHA)
        layer = buf.subsurface((0, 0, w, h))
        layer.fill((0, 0, 0, 0))
        return layer

def blur_surface(surface, factor=10):
    """«Мыльная» копия картинки: уменьшаем в factor раз и растягиваем обратно. Дёшево и без циклов."""
    w, h = surface.get_size()
    small = pygame.transform.smoothscale(surface, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))

# кольца полутени: (насколько раздуть фигуру, м; доля непрозрачности), от внешнего к внутреннему
SOFT_SHADOW_RINGS = ((0.14, 0.25), (0.07, 0.50), (0.0, 0.75), (-0.07, 1.0))

def blur_silhouette(surface, factor):
    """Размытая копия чёрного силуэта."""
    if factor < 2:
        return surface
    w, h = surface.get_size()
    pad = 2 * factor
    size = (w + 2 * pad, h + 2 * pad)
    padded = pygame.Surface(size, pygame.SRCALPHA)
    padded.blit(surface, (pad, pad))
    small = pygame.transform.smoothscale(
        padded, (max(1, size[0] // factor), max(1, size[1] // factor)))
    return pygame.transform.smoothscale(small, size)

def draw_soft_shadow(screen, alpha_layer, rings, color, alpha):
    """rings: [(доля alpha, [многоугольники на экране]), ...] от самого широкого к узкому."""
    points = [p for poly in rings[0][1] for p in poly]
    if not points:
        return
    x0 = math.floor(min(x for x, _ in points))
    y0 = math.floor(min(y for _, y in points))
    x1 = math.ceil(max(x for x, _ in points))
    y1 = math.ceil(max(y for _, y in points))
    area = pygame.Rect(x0, y0, x1 - x0 + 1, y1 - y0 + 1).clip(screen.get_rect())
    if area.w <= 0 or area.h <= 0:
        return
    layer = alpha_layer.begin(area.size)
    for k, polys in rings:
        rgba = (*color, round(alpha * k))
        for poly in polys:
            pygame.draw.polygon(layer, rgba, [(x - area.x, y - area.y) for x, y in poly])
    screen.blit(layer, area.topleft)